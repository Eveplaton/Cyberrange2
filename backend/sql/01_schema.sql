-- cyber-range-pro · SQLite 建表脚本（从零开始）
-- 与 backend/app/models.py 的 23 张表一致；执行顺序见 docs/数据库初始化与迁移.md

PRAGMA foreign_keys = ON;

CREATE TABLE competitions (
	id INTEGER NOT NULL, 
	title VARCHAR(128) NOT NULL, 
	start_at INTEGER, 
	end_at INTEGER, 
	status VARCHAR(16) NOT NULL, 
	team_mode VARCHAR(16) NOT NULL, 
	team_size INTEGER NOT NULL, 
	paused_start INTEGER, 
	paused_end INTEGER, 
	is_dark_mode INTEGER NOT NULL, 
	dark_mode_time INTEGER, 
	dark_mode_ledger_id INTEGER, 
	timeout_minutes INTEGER NOT NULL, 
	timeout_rate FLOAT NOT NULL, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE permissions (
	id INTEGER NOT NULL, 
	code VARCHAR(64) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code)
);

CREATE TABLE roles (
	id INTEGER NOT NULL, 
	code VARCHAR(32) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code)
);

CREATE TABLE users (
	id INTEGER NOT NULL, 
	username VARCHAR(64) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	token_version INTEGER NOT NULL, 
	expires_at INTEGER, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (username)
);

CREATE TABLE announcements (
	id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	title VARCHAR(128) NOT NULL, 
	content TEXT, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id)
);

CREATE TABLE audit_logs (
	id INTEGER NOT NULL, 
	actor_id INTEGER NOT NULL, 
	action VARCHAR(64) NOT NULL, 
	result_code VARCHAR(16), 
	target VARCHAR(255), 
	before_snapshot TEXT, 
	after_snapshot TEXT, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(actor_id) REFERENCES users (id)
);

CREATE TABLE blood_rules (
	id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	rank_start INTEGER NOT NULL, 
	rank_end INTEGER NOT NULL, 
	bonus_type VARCHAR(16) NOT NULL, 
	bonus_value FLOAT NOT NULL, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (competition_id, rank_start, rank_end), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id)
);

CREATE TABLE challenges (
	id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	title VARCHAR(128) NOT NULL, 
	description TEXT, 
	category VARCHAR(16), 
	difficulty VARCHAR(16), 
	is_dynamic INTEGER NOT NULL, 
	static_flag VARCHAR(255), 
	initial_score FLOAT NOT NULL, 
	decay_step FLOAT, 
	low_rate FLOAT NOT NULL, 
	flag_check_mode VARCHAR(16) NOT NULL, 
	is_published INTEGER NOT NULL, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id)
);

CREATE TABLE role_permissions (
	role_id INTEGER NOT NULL, 
	permission_id INTEGER NOT NULL, 
	PRIMARY KEY (role_id, permission_id), 
	FOREIGN KEY(role_id) REFERENCES roles (id), 
	FOREIGN KEY(permission_id) REFERENCES permissions (id)
);

CREATE TABLE teams (
	id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	network_name VARCHAR(64), 
	network_subnet VARCHAR(32), 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (competition_id, name), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id)
);

CREATE TABLE user_roles (
	user_id INTEGER NOT NULL, 
	role_id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	granted_by INTEGER, 
	granted_at INTEGER, 
	PRIMARY KEY (user_id, role_id, competition_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(role_id) REFERENCES roles (id), 
	FOREIGN KEY(granted_by) REFERENCES users (id)
);

CREATE TABLE challenge_attachments (
	id INTEGER NOT NULL, 
	challenge_id INTEGER NOT NULL, 
	file_name VARCHAR(255) NOT NULL, 
	file_url VARCHAR(500) NOT NULL, 
	file_size INTEGER, 
	file_hash VARCHAR(128), 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(challenge_id) REFERENCES challenges (id)
);

CREATE TABLE challenge_images (
	id INTEGER NOT NULL, 
	challenge_id INTEGER NOT NULL, 
	docker_image VARCHAR(255) NOT NULL, 
	flag_env_name VARCHAR(64), 
	PRIMARY KEY (id), 
	FOREIGN KEY(challenge_id) REFERENCES challenges (id)
);

CREATE TABLE instances (
	id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	team_id INTEGER NOT NULL, 
	challenge_id INTEGER NOT NULL, 
	started_by INTEGER, 
	dynamic_flag VARCHAR(255), 
	status VARCHAR(16) NOT NULL, 
	expires_at INTEGER, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id), 
	FOREIGN KEY(team_id) REFERENCES teams (id), 
	FOREIGN KEY(challenge_id) REFERENCES challenges (id), 
	FOREIGN KEY(started_by) REFERENCES users (id)
);

CREATE TABLE submissions (
	id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	team_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	challenge_id INTEGER NOT NULL, 
	submitted_flag VARCHAR(255), 
	is_correct INTEGER NOT NULL, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id), 
	FOREIGN KEY(team_id) REFERENCES teams (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(challenge_id) REFERENCES challenges (id)
);

CREATE TABLE team_invites (
	id INTEGER NOT NULL, 
	team_id INTEGER NOT NULL, 
	code VARCHAR(32) NOT NULL, 
	expires_at INTEGER, 
	used_by INTEGER, 
	used_at INTEGER, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(team_id) REFERENCES teams (id), 
	UNIQUE (code), 
	FOREIGN KEY(used_by) REFERENCES users (id)
);

CREATE TABLE team_members (
	team_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	member_role VARCHAR(16) NOT NULL, 
	joined_at INTEGER, 
	PRIMARY KEY (team_id, user_id), 
	UNIQUE (competition_id, user_id), 
	FOREIGN KEY(team_id) REFERENCES teams (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE writeups (
	id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	challenge_id INTEGER NOT NULL, 
	team_id INTEGER, 
	user_id INTEGER, 
	title VARCHAR(128) NOT NULL, 
	content TEXT, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id), 
	FOREIGN KEY(challenge_id) REFERENCES challenges (id), 
	FOREIGN KEY(team_id) REFERENCES teams (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE challenge_image_ports (
	id INTEGER NOT NULL, 
	image_id INTEGER NOT NULL, 
	container_port INTEGER NOT NULL, 
	protocol VARCHAR(8) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (image_id, container_port, protocol), 
	FOREIGN KEY(image_id) REFERENCES challenge_images (id)
);

CREATE TABLE cheat_logs (
	id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	submitter_team_id INTEGER NOT NULL, 
	owner_team_id INTEGER, 
	challenge_id INTEGER NOT NULL, 
	submission_id INTEGER, 
	cheat_type VARCHAR(16) NOT NULL, 
	action_taken VARCHAR(16) NOT NULL, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id), 
	FOREIGN KEY(submitter_team_id) REFERENCES teams (id), 
	FOREIGN KEY(owner_team_id) REFERENCES teams (id), 
	FOREIGN KEY(challenge_id) REFERENCES challenges (id), 
	FOREIGN KEY(submission_id) REFERENCES submissions (id)
);

CREATE TABLE instance_containers (
	id INTEGER NOT NULL, 
	instance_id INTEGER NOT NULL, 
	image_id INTEGER NOT NULL, 
	container_id VARCHAR(128), 
	ip_address VARCHAR(64), 
	status VARCHAR(16) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(instance_id) REFERENCES instances (id), 
	FOREIGN KEY(image_id) REFERENCES challenge_images (id)
);

CREATE TABLE score_ledger (
	id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	team_id INTEGER NOT NULL, 
	challenge_id INTEGER, 
	submission_id INTEGER, 
	score_type VARCHAR(24) NOT NULL, 
	points FLOAT NOT NULL, 
	blood_rank INTEGER, 
	idem_key VARCHAR(128), 
	reason VARCHAR(255), 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (competition_id, idem_key), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id), 
	FOREIGN KEY(team_id) REFERENCES teams (id), 
	FOREIGN KEY(challenge_id) REFERENCES challenges (id), 
	FOREIGN KEY(submission_id) REFERENCES submissions (id)
);

CREATE TABLE container_port_mappings (
	id INTEGER NOT NULL, 
	instance_container_id INTEGER NOT NULL, 
	container_port INTEGER NOT NULL, 
	host_port INTEGER NOT NULL, 
	protocol VARCHAR(8) NOT NULL, 
	active_flag INTEGER, 
	PRIMARY KEY (id), 
	UNIQUE (host_port, protocol, active_flag), 
	UNIQUE (instance_container_id, container_port, protocol), 
	FOREIGN KEY(instance_container_id) REFERENCES instance_containers (id)
);

