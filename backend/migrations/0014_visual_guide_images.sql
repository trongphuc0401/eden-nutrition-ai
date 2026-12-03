-- Visual guide fields on ingredients plus cover image presets per color group.
-- Additive and idempotent; safe to re-run and keeps RLS closed on new tables.

ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS image_url TEXT;
ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS image_source_url TEXT;
ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS image_license VARCHAR(120);
ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS image_author TEXT;
ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS image_status VARCHAR(20) NOT NULL DEFAULT 'missing';

ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS color_group VARCHAR(20);
ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS visual_role VARCHAR(30);
ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS visual_shape VARCHAR(40);
ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS cover_image_file VARCHAR(120);
ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS image_issue TEXT;
ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS image_suggestion TEXT;
ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS image_assignee VARCHAR(120);
ALTER TABLE ingredients ADD COLUMN IF NOT EXISTS image_notes TEXT;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ingredients_image_status_valid') THEN
        ALTER TABLE ingredients ADD CONSTRAINT ingredients_image_status_valid
            CHECK (image_status IN ('auto', 'verified', 'rejected', 'missing'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ingredients_color_group_valid') THEN
        ALTER TABLE ingredients ADD CONSTRAINT ingredients_color_group_valid
            CHECK (color_group IS NULL OR color_group IN ('orange', 'yellow', 'red', 'green', 'purple', 'cream', 'neutral'));
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS ingredients_color_group_idx
    ON ingredients (color_group) WHERE allowed_for_smoothie;

CREATE TABLE IF NOT EXISTS smoothie_cover_images (
    color_group VARCHAR(20) PRIMARY KEY,
    cover_image_file VARCHAR(120) NOT NULL UNIQUE,
    style_guide TEXT NOT NULL,
    example_ingredients TEXT,
    target_variants VARCHAR(120),
    image_url TEXT,
    image_license VARCHAR(120),
    variant_urls TEXT[] NOT NULL DEFAULT '{}',
    assignee VARCHAR(120),
    notes TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT smoothie_cover_images_color_valid
        CHECK (color_group IN ('orange', 'yellow', 'red', 'green', 'purple', 'cream', 'neutral'))
);

ALTER TABLE smoothie_cover_images ENABLE ROW LEVEL SECURITY;
