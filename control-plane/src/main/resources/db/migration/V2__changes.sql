-- The numbers before and after the rebuild, for the person who decides. JSON null when there is nothing to show.
ALTER TABLE verdict ADD COLUMN changes jsonb NOT NULL DEFAULT 'null';
