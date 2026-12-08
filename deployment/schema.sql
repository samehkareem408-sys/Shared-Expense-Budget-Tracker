-- SpendWise MySQL schema, generated from the SQLAlchemy models (src/app/models).
-- The application also creates these tables automatically on start.

CREATE TABLE categories (
	category_id INTEGER NOT NULL AUTO_INCREMENT, 
	category_name VARCHAR(60) NOT NULL, 
	description VARCHAR(255), 
	active BOOL NOT NULL, 
	PRIMARY KEY (category_id), 
	UNIQUE (category_name)
);

CREATE TABLE users (
	user_id INTEGER NOT NULL AUTO_INCREMENT, 
	full_name VARCHAR(100) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	created_at DATETIME NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	PRIMARY KEY (user_id), 
	UNIQUE (email)
);

CREATE TABLE `groups` (
	group_id INTEGER NOT NULL AUTO_INCREMENT, 
	group_name VARCHAR(100) NOT NULL, 
	description VARCHAR(255), 
	invite_code VARCHAR(16) NOT NULL, 
	created_by INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	currency_code VARCHAR(3) NOT NULL, 
	PRIMARY KEY (group_id), 
	UNIQUE (invite_code), 
	FOREIGN KEY(created_by) REFERENCES users (user_id)
);

CREATE TABLE notifications (
	notification_id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	type VARCHAR(30) NOT NULL, 
	message VARCHAR(500) NOT NULL, 
	created_at DATETIME NOT NULL, 
	is_read BOOL NOT NULL, 
	PRIMARY KEY (notification_id), 
	FOREIGN KEY(user_id) REFERENCES users (user_id)
);

CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE TABLE budgets (
	budget_id INTEGER NOT NULL AUTO_INCREMENT, 
	group_id INTEGER NOT NULL, 
	created_by INTEGER NOT NULL, 
	budget_name VARCHAR(100) NOT NULL, 
	limit_amount NUMERIC(12, 2) NOT NULL, 
	start_date DATE NOT NULL, 
	end_date DATE NOT NULL, 
	threshold_percent INTEGER NOT NULL, 
	PRIMARY KEY (budget_id), 
	CONSTRAINT ck_budget_limit CHECK (limit_amount > 0), 
	FOREIGN KEY(group_id) REFERENCES `groups` (group_id), 
	FOREIGN KEY(created_by) REFERENCES users (user_id)
);

CREATE INDEX ix_budgets_group_id ON budgets (group_id);

CREATE TABLE expenses (
	expense_id INTEGER NOT NULL AUTO_INCREMENT, 
	group_id INTEGER NOT NULL, 
	paid_by INTEGER NOT NULL, 
	category_id INTEGER NOT NULL, 
	title VARCHAR(120) NOT NULL, 
	amount NUMERIC(12, 2) NOT NULL, 
	expense_date DATE NOT NULL, 
	split_method VARCHAR(20) NOT NULL, 
	notes TEXT, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (expense_id), 
	CONSTRAINT ck_expense_amount CHECK (amount > 0), 
	FOREIGN KEY(group_id) REFERENCES `groups` (group_id), 
	FOREIGN KEY(paid_by) REFERENCES users (user_id), 
	FOREIGN KEY(category_id) REFERENCES categories (category_id)
);

CREATE INDEX ix_expenses_group_id ON expenses (group_id);

CREATE INDEX ix_expenses_expense_date ON expenses (expense_date);

CREATE TABLE memberships (
	membership_id INTEGER NOT NULL AUTO_INCREMENT, 
	group_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	`role` VARCHAR(20) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	joined_at DATETIME NOT NULL, 
	PRIMARY KEY (membership_id), 
	CONSTRAINT uq_group_user UNIQUE (group_id, user_id), 
	FOREIGN KEY(group_id) REFERENCES `groups` (group_id), 
	FOREIGN KEY(user_id) REFERENCES users (user_id)
);

CREATE TABLE expense_shares (
	share_id INTEGER NOT NULL AUTO_INCREMENT, 
	expense_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	share_amount NUMERIC(12, 2) NOT NULL, 
	PRIMARY KEY (share_id), 
	CONSTRAINT uq_expense_user UNIQUE (expense_id, user_id), 
	CONSTRAINT ck_share_amount CHECK (share_amount > 0), 
	FOREIGN KEY(expense_id) REFERENCES expenses (expense_id), 
	FOREIGN KEY(user_id) REFERENCES users (user_id)
);

