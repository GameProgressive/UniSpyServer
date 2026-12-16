-- Apply after protocol_schemas, sce and publishers with backend workers stopped.
BEGIN;
SET LOCAL lock_timeout = '10s';

-- SET SCHEMA preserves table identity, dependent sequences, indexes and FKs.
-- A partial deployment with two copies must be reconciled explicitly.
DO $move$
DECLARE
    source_schema text;
    relation text;
BEGIN
    FOR source_schema, relation IN VALUES
        ('gamespy', 'chat_channel_caches'),
        ('gamespy', 'chat_user_caches'),
        ('gamespy', 'chat_channel_user_caches'),
        ('sce', 'mls_channels'),
        ('sce', 'mls_channel_players'),
        ('gamespy', 'arcade_chatclubs')
    LOOP
        IF to_regclass(format('%I.%I', source_schema, relation)) IS NOT NULL THEN
            IF to_regclass(format('common.%I', relation)) IS NOT NULL THEN
                RAISE EXCEPTION 'Conflicting chat relation % in % and common', relation, source_schema;
            END IF;
            EXECUTE format('ALTER TABLE %I.%I SET SCHEMA common', source_schema, relation);
        ELSIF to_regclass(format('common.%I', relation)) IS NULL THEN
            RAISE EXCEPTION 'Missing chat relation %.%', source_schema, relation;
        END IF;
    END LOOP;
END
$move$;

-- Always join on (protocol, application, channel_id). Directory rows are
-- metadata only and must never be interpreted as live memberships.
CREATE OR REPLACE VIEW common.chat_channels AS
    SELECT 'peerchat'::text AS protocol, game_name::text AS application,
           channel_name::text AS channel_id, room_name::text AS title,
           max_num_user AS capacity
    FROM common.chat_channel_caches
    UNION ALL
    SELECT 'mls', app_id::text, channelid::text, name, max_players
    FROM common.mls_channels
    UNION ALL
    SELECT 'arcade', 'chatclub', channel, title, NULL::integer
    FROM common.arcade_chatclubs;

CREATE OR REPLACE VIEW common.chat_members AS
    SELECT 'peerchat'::text AS protocol, c.game_name::text AS application,
           c.channel_name::text AS channel_id, m.nick_name::text AS member_id
    FROM common.chat_channel_user_caches m
    JOIN common.chat_channel_caches c USING (channel_name)
    UNION ALL
    SELECT 'mls', c.app_id::text, c.channelid::text, p.accountid::text
    FROM common.mls_channel_players p
    JOIN common.mls_channels c ON c.channelid=p.channel_id;
COMMIT;
