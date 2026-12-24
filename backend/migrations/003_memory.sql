CREATE TABLE inbox(id TEXT PRIMARY KEY,body TEXT NOT NULL,stamp TEXT NOT NULL,task_id TEXT REFERENCES tasks(id),memo TEXT);
CREATE TABLE memo_links(task_id TEXT REFERENCES tasks(id),memo TEXT NOT NULL,PRIMARY KEY(task_id,memo));
CREATE TABLE reports(memo TEXT PRIMARY KEY,kind TEXT NOT NULL,snapshot TEXT NOT NULL,stamp TEXT NOT NULL);
CREATE TABLE note_ops(agent TEXT,key TEXT,fingerprint TEXT,memo TEXT,PRIMARY KEY(agent,key));
