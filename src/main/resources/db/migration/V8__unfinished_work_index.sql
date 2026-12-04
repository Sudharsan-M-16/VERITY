CREATE INDEX work_unfinished_by_id ON work_items (work_id)
WHERE status IN ('READY','RETRY','WAITING');
