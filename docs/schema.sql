-- Sinh tự động từ backend/app/models.py (schema v3, migration 0002)

CREATE TYPE user_role AS ENUM ('learner', 'admin');
CREATE TYPE document_visibility AS ENUM ('private', 'public');
CREATE TYPE document_status AS ENUM ('pending', 'processing', 'ready', 'failed');
CREATE TYPE job_status AS ENUM ('queued', 'processing', 'ready', 'failed');
CREATE TYPE difficulty_level AS ENUM ('easy', 'medium', 'hard');
CREATE TYPE content_type AS ENUM ('summary', 'explanation', 'quiz', 'term');
CREATE TYPE question_type AS ENUM ('fill_blank', 'true_false', 'matching');
CREATE TYPE event_type AS ENUM ('scroll', 'visibility', 'focus', 'blur', 'tab_visible', 'tab_hidden', 'selection', 'repeat_read', 'font_resize', 'zoom', 'dwell', 'abandon');
CREATE TYPE feedback_type AS ENUM ('helpful', 'not_helpful', 'skipped');

CREATE TABLE users (
	id UUID NOT NULL, 
	email VARCHAR(320) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	display_name VARCHAR(120), 
	role user_role DEFAULT 'learner' NOT NULL, 
	is_active BOOLEAN DEFAULT true NOT NULL, 
	reading_speed_wpm FLOAT, 
	threshold INTEGER DEFAULT '4' NOT NULL, 
	ai_generation_count INTEGER DEFAULT '0' NOT NULL, 
	ai_generation_reset_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_users_threshold CHECK (threshold BETWEEN 3 AND 8)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE documents (
	id UUID NOT NULL, 
	owner_id UUID, 
	title VARCHAR(500) NOT NULL, 
	original_filename VARCHAR(255), 
	storage_path VARCHAR(500), 
	size_bytes INTEGER, 
	source VARCHAR(500), 
	license VARCHAR(200), 
	sha256 VARCHAR(64), 
	file_path VARCHAR(500), 
	num_pages INTEGER, 
	is_single_column BOOLEAN DEFAULT true NOT NULL, 
	split VARCHAR(10), 
	visibility document_visibility DEFAULT 'private' NOT NULL, 
	status document_status DEFAULT 'pending' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_documents_split CHECK (split IN ('train', 'test')), 
	FOREIGN KEY(owner_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_documents_owner_id ON documents (owner_id);
CREATE INDEX ix_documents_owner_status ON documents (owner_id, status);

CREATE TABLE refresh_tokens (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	token_hash VARCHAR(64) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX ix_refresh_tokens_token_hash ON refresh_tokens (token_hash);
CREATE INDEX ix_refresh_tokens_user_id ON refresh_tokens (user_id);

CREATE TABLE ingest_jobs (
	id UUID NOT NULL, 
	document_id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	status job_status DEFAULT 'queued' NOT NULL, 
	stage VARCHAR(50), 
	progress INTEGER DEFAULT '0' NOT NULL, 
	error TEXT, 
	attempts INTEGER DEFAULT '0' NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE, 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_ingest_jobs_document_id ON ingest_jobs (document_id);
CREATE INDEX ix_ingest_jobs_user_id ON ingest_jobs (user_id);

CREATE TABLE paragraphs (
	id UUID NOT NULL, 
	document_id UUID NOT NULL, 
	ordinal INTEGER NOT NULL, 
	page_no INTEGER DEFAULT '1' NOT NULL, 
	text TEXT NOT NULL, 
	char_start INTEGER, 
	char_end INTEGER, 
	bbox JSONB, 
	intrinsic_score FLOAT, 
	intrinsic_level difficulty_level, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_paragraph_doc_ordinal UNIQUE (document_id, ordinal), 
	CONSTRAINT ck_paragraphs_score CHECK (intrinsic_score BETWEEN 0 AND 1), 
	CONSTRAINT ck_paragraphs_char_order CHECK (char_start <= char_end), 
	FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE
);

CREATE INDEX ix_paragraphs_document_id ON paragraphs (document_id);
CREATE INDEX ix_paragraphs_page_no ON paragraphs (page_no);

CREATE TABLE sessions (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	document_id UUID NOT NULL, 
	session_no INTEGER DEFAULT '1' NOT NULL, 
	adaptive_enabled BOOLEAN DEFAULT true NOT NULL, 
	initial_threshold INTEGER DEFAULT '4' NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	ended_at TIMESTAMP WITH TIME ZONE, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_sessions_init_threshold CHECK (initial_threshold BETWEEN 3 AND 8), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE
);

CREATE INDEX ix_sessions_document_id ON sessions (document_id);
CREATE INDEX ix_sessions_user_id ON sessions (user_id);

CREATE TABLE contents (
	id UUID NOT NULL, 
	paragraph_id UUID NOT NULL, 
	type content_type NOT NULL, 
	target VARCHAR(200), 
	question_type question_type, 
	content TEXT NOT NULL, 
	citations JSONB DEFAULT '[]' NOT NULL, 
	options JSONB, 
	answer TEXT, 
	source_sentence TEXT, 
	model VARCHAR(100), 
	prompt_version VARCHAR(50), 
	is_valid BOOLEAN DEFAULT true NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(paragraph_id) REFERENCES paragraphs (id) ON DELETE CASCADE
);

CREATE INDEX ix_contents_paragraph_id ON contents (paragraph_id);
CREATE UNIQUE INDEX uq_contents_para_type ON contents (paragraph_id, type) WHERE type IN ('summary', 'explanation');
CREATE UNIQUE INDEX uq_contents_term ON contents (paragraph_id, type, target) WHERE type = 'term';

CREATE TABLE events (
	id UUID NOT NULL, 
	session_id UUID NOT NULL, 
	paragraph_id UUID, 
	event_type event_type NOT NULL, 
	value JSONB, 
	occurred_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(session_id) REFERENCES sessions (id) ON DELETE CASCADE, 
	FOREIGN KEY(paragraph_id) REFERENCES paragraphs (id) ON DELETE SET NULL
);

CREATE INDEX ix_events_paragraph_id ON events (paragraph_id);
CREATE INDEX ix_events_session_id ON events (session_id);
CREATE INDEX ix_events_session_time ON events (session_id, occurred_at);
CREATE INDEX ix_events_session_type ON events (session_id, event_type);

CREATE TABLE logs (
	id SERIAL NOT NULL, 
	session_id UUID, 
	level VARCHAR(20) DEFAULT 'info' NOT NULL, 
	message TEXT NOT NULL, 
	meta JSONB, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(session_id) REFERENCES sessions (id) ON DELETE SET NULL
);

CREATE INDEX ix_logs_session_id ON logs (session_id);

CREATE TABLE sentences (
	id UUID NOT NULL, 
	paragraph_id UUID NOT NULL, 
	ordinal INTEGER NOT NULL, 
	text TEXT NOT NULL, 
	char_start INTEGER NOT NULL, 
	char_end INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_sentence_para_ordinal UNIQUE (paragraph_id, ordinal), 
	CONSTRAINT ck_sentences_char_order CHECK (char_start <= char_end), 
	FOREIGN KEY(paragraph_id) REFERENCES paragraphs (id) ON DELETE CASCADE
);

CREATE INDEX ix_sentences_paragraph_id ON sentences (paragraph_id);

CREATE TABLE quizzes (
	id UUID NOT NULL, 
	session_id UUID NOT NULL, 
	content_id UUID NOT NULL, 
	round_no INTEGER NOT NULL, 
	selected_answer TEXT, 
	is_correct BOOLEAN, 
	answered_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_quizzes_session_content_round UNIQUE (session_id, content_id, round_no), 
	CONSTRAINT ck_quizzes_round CHECK (round_no IN (1, 2)), 
	FOREIGN KEY(session_id) REFERENCES sessions (id) ON DELETE CASCADE, 
	FOREIGN KEY(content_id) REFERENCES contents (id) ON DELETE CASCADE
);

CREATE INDEX ix_quizzes_content_id ON quizzes (content_id);
CREATE INDEX ix_quizzes_session_id ON quizzes (session_id);

CREATE TABLE suggestions (
	id UUID NOT NULL, 
	session_id UUID NOT NULL, 
	content_id UUID NOT NULL, 
	feedback feedback_type, 
	shown_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_suggestions_session_content UNIQUE (session_id, content_id), 
	FOREIGN KEY(session_id) REFERENCES sessions (id) ON DELETE CASCADE, 
	FOREIGN KEY(content_id) REFERENCES contents (id) ON DELETE CASCADE
);

CREATE INDEX ix_suggestions_content_id ON suggestions (content_id);
CREATE INDEX ix_suggestions_session_id ON suggestions (session_id);
