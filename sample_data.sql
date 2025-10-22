USE college_events;

INSERT INTO users (name, email, password, role, admission_no) VALUES
('Alice Student', 'alice@example.com', '$2b$12$EXAMPLEHASHALICE0000000000000000000000', 'student', 'tl23btcs0001'),
('Bob Smith', 'bob@example.com', '$2b$12$EXAMPLEHASHBOB0000000000000000000000000', 'student', 'tl23btcs0002'),
('Prof Admin', 'prof@example.com', '$2b$12$EXAMPLEHASHADMIN00000000000000000000000', 'admin', NULL);

INSERT INTO events (title, description, start_datetime, end_datetime, location, created_by) VALUES
('Coding Workshop', 'Intro to Python', '2025-11-20 10:00:00', '2025-11-20 16:00:00', 'Room 101', 3),
('Robotics Seminar', 'Basics of Robotics', '2025-11-25 09:00:00', '2025-11-25 12:00:00', 'Auditorium', 3);
