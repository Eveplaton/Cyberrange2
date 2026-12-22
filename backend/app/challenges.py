"""题目、附件、提交判题。"""
import hashlib
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import delete, select

from app.audit import write as write_audit
from app.config import settings
from app.deps import current_user
from app.models import (
    Challenge,
    ChallengeAttachment,
    ChallengeImage,
    ChallengeImagePort,
    CheatLog,
    Competition,
    Instance,
    ScoreLedger,
    Submission,
    Team,
    TeamMember,
    User,
    utcnow,
)
from app.rbac import has_competition_permission, require_competition_permission
from app.schemas import ChallengeCreate, ChallengeUpdate, SubmitFlag
from app.scoring import blood_bonus, current_score, flag_matches, normalize_flag, solve_count
from app.security import decrypt_flag, flag_hash, mask_value

router = APIRouter(prefix='/api/contests/{contest_id}/challenges', tags=['challenges'])
dl_router = APIRouter(prefix='/api/contests/{contest_id}', tags=['challenges'])


def _player_team(db, contest_id: int, user_id: int) -> Team | None:
    return db.scalar(
        select(Team).join(TeamMember, TeamMember.team_id == Team.id)
        .where(Team.competition_id == contest_id, TeamMember.user_id == user_id))


def _challenge_view(db, c: Challenge, team: Team | None) -> dict:
    solved = False
    if team is not None:
        solved = db.scalar(select(ScoreLedger).where(
            ScoreLedger.team_id == team.id, ScoreLedger.challenge_id == c.id,
            ScoreLedger.score_type == 'solve')) is not None
    return {
        'id': c.id, 'title': c.title, 'category': c.category, 'difficulty': c.difficulty,
        'score': round(current_score(c, solve_count(db, c.id)), 2),
        'solved': solved, 'is_dynamic': c.is_dynamic, 'is_published': c.is_published,
    }


def _can_view(db, contest: Competition, c: Challenge, team: Team | None, user_id: int) -> bool:
    if has_competition_permission(db, contest.id, user_id):
        return True
    if team is None or team.status != 'active':
        return False
    if contest.status != 'running' or not c.is_published:
        return False
    return True


# ------------------------------------------------------------------ 题目 CRUD
@router.get('')
def list_challenges(contest_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        contest = db.get(Competition, contest_id)
        if contest is None:
            raise HTTPException(404, '比赛不存在')
        team = _player_team(db, contest_id, user.id)
        rows = db.scalars(select(Challenge).where(Challenge.competition_id == contest_id).order_by(Challenge.id)).all()
        data = [_challenge_view(db, c, team) for c in rows if _can_view(db, contest, c, team, user.id)]
        return {'code': 0, 'message': '获取成功', 'data': data}


@router.get('/{challenge_id}')
def challenge_detail(contest_id: int, challenge_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        contest = db.get(Competition, contest_id)
        c = db.get(Challenge, challenge_id)
        if contest is None or c is None or c.competition_id != contest_id:
            raise HTTPException(404, '题目不存在')
        team = _player_team(db, contest_id, user.id)
        if not _can_view(db, contest, c, team, user.id):
            raise HTTPException(403, '无权查看该题目')
        attachments = db.scalars(select(ChallengeAttachment).where(
            ChallengeAttachment.challenge_id == c.id)).all()
        return {'code': 0, 'message': '获取成功', 'data': {
            **_challenge_view(db, c, team),
            'description': c.description,
            'attachments': [{'id': a.id, 'file_name': a.file_name, 'file_size': a.file_size} for a in attachments],
        }}


@router.post('')
def create_challenge(contest_id: int, body: ChallengeCreate, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='challenge.create')
        stored_flag = None
        if not body.is_dynamic and body.static_flag:
            stored_flag = flag_hash(normalize_flag(body.static_flag, body.flag_check_mode))
        c = Challenge(
            competition_id=contest_id, title=body.title.strip(), category=body.category,
            difficulty=body.difficulty, description=body.description,
            initial_score=body.initial_score, decay_step=body.decay_step, low_rate=body.low_rate,
            is_dynamic=body.is_dynamic, static_flag=stored_flag,
            flag_check_mode=body.flag_check_mode, is_published=0)
        db.add(c)
        db.flush()
        if body.is_dynamic:
            # 动态题：同时建立镜像模板与端口模板，供启动实例时生成容器/端口映射
            img = ChallengeImage(
                challenge_id=c.id,
                docker_image=(body.docker_image or 'cyberrange/web-signin:latest').strip(),
                flag_env_name=(body.flag_env_name or 'FLAG').strip(),
            )
            db.add(img)
            db.flush()
            db.add(ChallengeImagePort(image_id=img.id, container_port=body.container_port or 80, protocol='tcp'))
        write_audit(db, actor_id=user.id, action='challenge.create', result='success',
                    target=f'challenge:{c.id}', after={'title': c.title, 'is_dynamic': body.is_dynamic})
        db.commit()
        return {'code': 0, 'message': '创建成功', 'data': {'id': c.id, 'title': c.title}}


@router.patch('/{challenge_id}')
def update_challenge(contest_id: int, challenge_id: int, body: ChallengeUpdate, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='challenge.update')
        c = db.get(Challenge, challenge_id)
        if c is None or c.competition_id != contest_id:
            raise HTTPException(404, '题目不存在')
        fields = body.model_dump(exclude_unset=True)
        if 'static_flag' in fields and fields['static_flag'] and not c.is_dynamic:
            mode = fields.get('flag_check_mode', c.flag_check_mode)
            fields['static_flag'] = flag_hash(normalize_flag(fields['static_flag'], mode))
        for key, value in fields.items():
            setattr(c, key, value)
        write_audit(db, actor_id=user.id, action='challenge.update', result='success', target=f'challenge:{challenge_id}')
        db.commit()
        return {'code': 0, 'message': '已更新', 'data': {'id': c.id}}


@router.delete('/{challenge_id}')
def delete_challenge(contest_id: int, challenge_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='challenge.delete')
        c = db.get(Challenge, challenge_id)
        if c is None or c.competition_id != contest_id:
            raise HTTPException(404, '题目不存在')
        from sqlalchemy import delete
        db.execute(delete(ChallengeAttachment).where(ChallengeAttachment.challenge_id == challenge_id))
        db.execute(delete(ScoreLedger).where(ScoreLedger.challenge_id == challenge_id))
        db.execute(delete(Submission).where(Submission.challenge_id == challenge_id))
        db.execute(delete(Instance).where(Instance.challenge_id == challenge_id))
        write_audit(db, actor_id=user.id, action='challenge.delete', result='success',
                    target=f'challenge:{challenge_id}', before={'title': c.title})
        db.delete(c)
        db.commit()
        return {'code': 0, 'message': '已删除', 'data': None}


# ------------------------------------------------------------------ 附件
@router.get('/{challenge_id}/attachments')
def list_attachments(contest_id: int, challenge_id: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        contest = db.get(Competition, contest_id)
        c = db.get(Challenge, challenge_id)
        if contest is None or c is None or c.competition_id != contest_id:
            raise HTTPException(404, '题目不存在')
        team = _player_team(db, contest_id, user.id)
        if not _can_view(db, contest, c, team, user.id):
            raise HTTPException(403, '无权查看该题附件')
        rows = db.scalars(select(ChallengeAttachment).where(ChallengeAttachment.challenge_id == challenge_id)).all()
        return {'code': 0, 'message': '获取成功', 'data': [
            {'id': a.id, 'file_name': a.file_name, 'file_size': a.file_size, 'file_hash': a.file_hash} for a in rows]}


@router.post('/{challenge_id}/attachments')
def upload_attachment(contest_id: int, challenge_id: int, request: Request, user: User = Depends(current_user),
                      file: UploadFile = File(...)):
    with request.app.state.sessions() as db:
        require_competition_permission(db, contest_id, user.id, action='challenge.attachment.upload')
        c = db.get(Challenge, challenge_id)
        if c is None or c.competition_id != contest_id:
            raise HTTPException(404, '题目不存在')
        data = file.file.read()
        fname = Path(file.filename or 'attachment').name
        dest_dir = Path(settings.upload_dir) / str(challenge_id)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / fname
        dest.write_bytes(data)
        att = ChallengeAttachment(challenge_id=challenge_id, file_name=fname, file_url=str(dest),
                                  file_size=len(data), file_hash=hashlib.sha256(data).hexdigest())
        db.add(att)
        write_audit(db, actor_id=user.id, action='challenge.attachment.upload', result='success',
                    target=f'challenge:{challenge_id}', after={'file_name': fname})
        db.commit()
        return {'code': 0, 'message': '上传成功', 'data': {'id': att.id, 'file_name': att.file_name}}


@dl_router.get('/attachments/{aid}/download')
def download_attachment(contest_id: int, aid: int, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        att = db.get(ChallengeAttachment, aid)
        if att is None:
            raise HTTPException(404, '附件不存在')
        c = db.get(Challenge, att.challenge_id)
        if c is None or c.competition_id != contest_id:
            raise HTTPException(404, '附件不存在')
        team = _player_team(db, contest_id, user.id)
        contest = db.get(Competition, contest_id)
        if not _can_view(db, contest, c, team, user.id):
            raise HTTPException(403, '无权下载该附件')
        path = Path(att.file_url)
        if not path.exists():
            raise HTTPException(404, '附件文件缺失')
        return FileResponse(path, filename=att.file_name)


# ------------------------------------------------------------------ 提交判题
@router.post('/{challenge_id}/submit')
def submit_flag(contest_id: int, challenge_id: int, body: SubmitFlag, request: Request, user: User = Depends(current_user)):
    with request.app.state.sessions() as db:
        contest = db.get(Competition, contest_id)
        c = db.get(Challenge, challenge_id)
        if contest is None or c is None or c.competition_id != contest_id:
            raise HTTPException(404, '题目不存在')
        team = _player_team(db, contest_id, user.id)
        if team is None or team.status != 'active':
            raise HTTPException(403, '请先报名并进入参赛区')
        if contest.status != 'running':
            raise HTTPException(409, '比赛当前不可提交')
        if not c.is_published:
            raise HTTPException(404, '题目不存在')

        solved = db.scalar(select(ScoreLedger).where(
            ScoreLedger.team_id == team.id, ScoreLedger.challenge_id == challenge_id,
            ScoreLedger.score_type == 'solve'))
        if solved is not None:
            return {'code': 0, 'message': '已解出', 'data': {'verdict': 'already_solved'}}

        verdict = None
        owner_team = None
        if c.is_dynamic:
            from app.instances import check_dynamic_submission
            verdict, owner_team = check_dynamic_submission(
                db, contest_id, challenge_id, team.id, body.flag, request.app.state.session_key)
            if verdict == 'no_instance':
                return {'code': 0, 'message': '请先启动实例', 'data': {'verdict': 'no_instance'}}
            correct = (verdict == 'correct')
        else:
            correct = flag_matches(body.flag, c.static_flag, c.flag_check_mode)

        sub = Submission(competition_id=contest_id, team_id=team.id, user_id=user.id,
                         challenge_id=challenge_id, submitted_flag=mask_value(body.flag),
                         is_correct=1 if correct else 0)
        db.add(sub)
        db.flush()
        if verdict == 'cross_team_flag':
            db.add(CheatLog(competition_id=contest_id, submitter_team_id=team.id, owner_team_id=owner_team,
                            challenge_id=challenge_id, submission_id=sub.id,
                            cheat_type='cross_team_flag', action_taken='blocked'))
            write_audit(db, actor_id=user.id, action='challenge.submit', result='success',
                        target=f'challenge:{challenge_id}', after={'verdict': 'cross_team_flag', 'blocked': True})
            db.commit()
            return {'code': 0, 'message': '答案错误', 'data': {'verdict': 'incorrect', 'blocked': True}}
        if not correct:
            write_audit(db, actor_id=user.id, action='challenge.submit', result='success',
                        target=f'challenge:{challenge_id}', after={'verdict': 'incorrect'})
            db.commit()
            return {'code': 0, 'message': '答案错误', 'data': {'verdict': 'incorrect'}}

        rank = solve_count(db, challenge_id) + 1
        base = current_score(c, rank - 1)
        # 超时扣分：开赛超过 timeout_minutes 分钟后，得分按 timeout_rate 折算（不低于低分下限）
        if contest.timeout_minutes and contest.timeout_minutes > 0 and contest.start_at:
            if (utcnow() - contest.start_at) > contest.timeout_minutes * 60:
                base = max(round(base * contest.timeout_rate, 2), round(c.initial_score * c.low_rate, 2))
        bonus, btype = blood_bonus(db, contest_id, rank, base)
        db.add(ScoreLedger(competition_id=contest_id, team_id=team.id, challenge_id=challenge_id,
                           submission_id=sub.id, score_type='solve', points=base, blood_rank=rank,
                           idem_key=f'solve:{team.id}:{challenge_id}', reason='解题'))
        if bonus > 0 and btype:
            db.add(ScoreLedger(competition_id=contest_id, team_id=team.id, challenge_id=challenge_id,
                               submission_id=sub.id, score_type=btype, points=bonus, blood_rank=rank,
                               idem_key=f'{btype}:{challenge_id}:{rank}', reason='血奖'))
        write_audit(db, actor_id=user.id, action='challenge.submit', result='success',
                    target=f'challenge:{challenge_id}', after={'verdict': 'correct', 'points': base, 'bonus': bonus})
        db.commit()
        return {'code': 0, 'message': '回答正确', 'data': {'verdict': 'correct', 'points': round(base, 2), 'bonus': round(bonus, 2)}}
