-- Preserve relation OIDs, foreign keys and the existing common directory views.
ALTER TABLE common.chat_user_caches RENAME COLUMN nick_name TO display_name;
ALTER TABLE common.chat_channel_user_caches RENAME COLUMN nick_name TO display_name;
ALTER TABLE common.chat_channel_caches RENAME COLUMN modes TO channel_modes;
ALTER TABLE common.chat_channel_caches RENAME COLUMN invited_nicks TO invitations;
ALTER TABLE common.chat_channel_caches RENAME COLUMN banned_nicks TO ban_rules;

-- Preserve ordering and unrecognized extensions. The password and capacity
-- columns remain authoritative for parameterized modes.
UPDATE common.chat_channel_caches c SET channel_modes = COALESCE((
    SELECT jsonb_agg(CASE code
        WHEN 'n' THEN 'no_external_messages'
        WHEN 't' THEN 'operator_only_topic'
        WHEN 'i' THEN 'invite_only'
        WHEN 'm' THEN 'moderated'
        WHEN 's' THEN 'secret'
        WHEN 'p' THEN 'private'
        WHEN 'q' THEN 'quiet'
        WHEN 'e' THEN 'limit_operators'
        ELSE code END ORDER BY position)
    FROM jsonb_array_elements_text(c.channel_modes) WITH ORDINALITY AS flags(code,position)
    WHERE code NOT IN ('l','k')
), '[]'::jsonb);

ALTER TABLE common.chat_channel_user_caches
    ADD COLUMN role varchar NOT NULL DEFAULT 'member',
    ADD COLUMN member_modes jsonb NOT NULL DEFAULT '[]'::jsonb;

UPDATE common.chat_channel_user_caches SET
    role = CASE WHEN is_channel_creator AND is_channel_operator THEN 'owner'
                WHEN is_channel_operator THEN 'operator' ELSE 'member' END,
    member_modes = CASE WHEN is_voiceable THEN '["voice"]'::jsonb ELSE '[]'::jsonb END;

ALTER TABLE common.chat_channel_user_caches
    DROP COLUMN is_channel_creator, DROP COLUMN is_channel_operator, DROP COLUMN is_voiceable,
    ADD CONSTRAINT chat_role_valid CHECK (role IN ('owner','operator','half_operator','member')),
    ADD CONSTRAINT chat_member_modes_array CHECK (jsonb_typeof(member_modes)='array');
