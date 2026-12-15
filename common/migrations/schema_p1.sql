-- One-time upgrade from the GameSpy P0 SQL schema. Run before starting the new backend.
-- Missing legacy columns or orphaned profile references abort the entire transaction.
BEGIN;
SET LOCAL search_path TO unispy;
SET LOCAL lock_timeout = '10s';

ALTER TABLE chat_channel_caches ALTER COLUMN key_values SET DEFAULT '{}'::jsonb;
UPDATE chat_channel_caches SET key_values = '{}'::jsonb WHERE key_values IS NULL;
ALTER TABLE chat_channel_caches ALTER COLUMN key_values SET NOT NULL;
ALTER TABLE chat_channel_caches ALTER COLUMN invited_nicks SET DEFAULT '[]'::jsonb;
UPDATE chat_channel_caches SET invited_nicks = '[]'::jsonb WHERE invited_nicks IS NULL;
ALTER TABLE chat_channel_caches ALTER COLUMN invited_nicks SET NOT NULL;
ALTER TABLE chat_channel_caches ALTER COLUMN update_time SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE chat_channel_caches ALTER COLUMN modes SET DEFAULT '[]'::jsonb;
ALTER TABLE chat_channel_caches ALTER COLUMN banned_nicks SET DEFAULT '[]'::jsonb;
UPDATE chat_channel_caches SET banned_nicks = '[]'::jsonb WHERE banned_nicks IS NULL;
ALTER TABLE chat_channel_caches ALTER COLUMN banned_nicks SET NOT NULL;

ALTER TABLE chat_user_caches ALTER COLUMN key_value SET DEFAULT '{}'::jsonb;
UPDATE chat_user_caches SET key_value = '{}'::jsonb WHERE key_value IS NULL;
ALTER TABLE chat_user_caches ALTER COLUMN key_value SET NOT NULL;
ALTER TABLE chat_user_caches ALTER COLUMN update_time SET DEFAULT CURRENT_TIMESTAMP;

CREATE TABLE IF NOT EXISTS frontend_info (
    id SERIAL NOT NULL,
    server_id UUID NOT NULL,
    server_name VARCHAR NOT NULL,
    external_ip VARCHAR NOT NULL,
    listening_ip INET NOT NULL,
    listening_port INTEGER NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id)
);

ALTER TABLE game_server_caches ALTER COLUMN update_time SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE game_server_caches ALTER COLUMN data SET DEFAULT '{}'::jsonb;
ALTER TABLE game_server_caches RENAME COLUMN avaliable TO available;

CREATE TABLE IF NOT EXISTS game_status_snapshot (
    id SERIAL NOT NULL,
    connection_id INTEGER NOT NULL,
    session_key TEXT NOT NULL,
    game_name TEXT NOT NULL,
    game_data JSONB NOT NULL,
    update_time TIMESTAMP WITHOUT TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    PRIMARY KEY (id)
);
CREATE UNIQUE INDEX IF NOT EXISTS snapshot_stream_game ON game_status_snapshot ((game_data ->> 'stream'), game_name, session_key, connection_id);

ALTER TABLE games RENAME COLUMN gameid TO game_id;
ALTER TABLE games RENAME COLUMN gamename TO game_name;
ALTER TABLE games RENAME COLUMN secretkey TO secret_key;
ALTER TABLE games ALTER COLUMN disabled SET DEFAULT false;

ALTER TABLE init_packet_caches ALTER COLUMN update_time SET DEFAULT CURRENT_TIMESTAMP;

ALTER TABLE messages RENAME COLUMN namespaceid TO namespace_id;
ALTER TABLE messages RENAME COLUMN from_user TO from_user_id;
ALTER TABLE messages RENAME COLUMN to_user TO to_user_id;
ALTER TABLE messages ALTER COLUMN date SET DEFAULT CURRENT_TIMESTAMP;

ALTER TABLE nat_result_caches ALTER COLUMN cookie TYPE bigint;
ALTER TABLE nat_result_caches ALTER COLUMN update_time SET DEFAULT CURRENT_TIMESTAMP;

ALTER TABLE partner RENAME COLUMN partnerid TO partner_id;
ALTER TABLE partner RENAME COLUMN partnername TO partner_name;

ALTER TABLE relay_server_caches ALTER COLUMN update_time SET DEFAULT CURRENT_TIMESTAMP;

ALTER TABLE sakestorage RENAME COLUMN tableid TO table_id;
UPDATE sakestorage SET record = '{}'::jsonb WHERE record IS NULL;
ALTER TABLE sakestorage ALTER COLUMN record SET NOT NULL;

ALTER TABLE users RENAME COLUMN emailverified TO email_verified;
ALTER TABLE users RENAME COLUMN lastip TO last_ip;
ALTER TABLE users RENAME COLUMN lastonline TO last_online;
ALTER TABLE users RENAME COLUMN createddate TO created_date;

ALTER TABLE chat_channel_user_caches ALTER COLUMN update_time SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE chat_channel_user_caches ALTER COLUMN key_values SET DEFAULT '{}'::jsonb;
UPDATE chat_channel_user_caches SET key_values = '{}'::jsonb WHERE key_values IS NULL;
ALTER TABLE chat_channel_user_caches ALTER COLUMN key_values SET NOT NULL;

ALTER TABLE grouplist RENAME COLUMN groupid TO group_id;
ALTER TABLE grouplist RENAME COLUMN gameid TO game_id;
ALTER TABLE grouplist RENAME COLUMN roomname TO room_name;
ALTER TABLE grouplist ADD PRIMARY KEY (group_id);
ALTER TABLE grouplist DROP CONSTRAINT IF EXISTS grouplist_groupid_key;

ALTER TABLE profiles RENAME COLUMN userid TO user_id;
ALTER TABLE profiles RENAME COLUMN serverflag TO server_flag;
ALTER TABLE profiles ALTER COLUMN server_flag SET DEFAULT 0;
ALTER TABLE profiles ALTER COLUMN status SET DEFAULT 0;
ALTER TABLE profiles RENAME COLUMN statstring TO status_string;
ALTER TABLE profiles ALTER COLUMN status_string SET DEFAULT 'I love UniSpy';
UPDATE profiles SET status_string = 'I love UniSpy' WHERE status_string IS NULL;
ALTER TABLE profiles ALTER COLUMN status_string SET NOT NULL;
ALTER TABLE profiles ALTER COLUMN extra_info SET DEFAULT '{}'::jsonb;
UPDATE profiles SET extra_info = '{}'::jsonb WHERE extra_info IS NULL;
ALTER TABLE profiles ALTER COLUMN extra_info SET NOT NULL;

ALTER TABLE black_list RENAME COLUMN profileid TO profile_id;
ALTER TABLE black_list RENAME COLUMN namespaceid TO namespace_id;
ALTER TABLE black_list RENAME COLUMN targetid TO target_id;
ALTER TABLE black_list ALTER COLUMN update_time SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE black_list ADD FOREIGN KEY (profile_id) REFERENCES profiles(id);

ALTER TABLE friend_list RENAME COLUMN profileid TO profile_id;
ALTER TABLE friend_list RENAME COLUMN targetid TO target_id;
ALTER TABLE friend_list RENAME COLUMN namespaceid TO namespace_id;
ALTER TABLE friend_list ALTER COLUMN update_time SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE friend_list ADD FOREIGN KEY (profile_id) REFERENCES profiles(id);
ALTER TABLE friend_list ADD FOREIGN KEY (target_id) REFERENCES profiles(id);

ALTER TABLE friend_request RENAME COLUMN sender_profileid TO sender_profile_id;
ALTER TABLE friend_request RENAME COLUMN receiver_profileid TO receiver_profile_id;
ALTER TABLE friend_request RENAME COLUMN namespaceid TO namespace_id;
ALTER TABLE friend_request ALTER COLUMN update_time SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE friend_request ADD FOREIGN KEY (receiver_profile_id) REFERENCES profiles(id);
ALTER TABLE friend_request ADD FOREIGN KEY (sender_profile_id) REFERENCES profiles(id);

ALTER TABLE pstorage RENAME COLUMN profileid TO profile_id;
ALTER TABLE pstorage RENAME COLUMN ptype TO persist_type;
ALTER TABLE pstorage RENAME COLUMN dindex TO data_index;
ALTER TABLE pstorage ALTER COLUMN update_time SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE pstorage ADD FOREIGN KEY (profile_id) REFERENCES profiles(id);

ALTER TABLE subprofiles RENAME COLUMN profileid TO profile_id;
ALTER TABLE subprofiles RENAME COLUMN uniquenick TO unique_nick;
ALTER TABLE subprofiles RENAME COLUMN namespaceid TO namespace_id;
ALTER TABLE subprofiles ALTER COLUMN namespace_id SET DEFAULT 0;
ALTER TABLE subprofiles RENAME COLUMN partnerid TO partner_id;
ALTER TABLE subprofiles ALTER COLUMN partner_id SET DEFAULT 0;
ALTER TABLE subprofiles RENAME COLUMN productid TO product_id;
ALTER TABLE subprofiles RENAME COLUMN gamename TO game_name;
ALTER TABLE subprofiles RENAME COLUMN cdkeyenc TO cd_key_enc;
ALTER TABLE subprofiles ALTER COLUMN firewall SET DEFAULT 0;
UPDATE subprofiles SET firewall = 0 WHERE firewall IS NULL;
ALTER TABLE subprofiles ALTER COLUMN firewall SET NOT NULL;
ALTER TABLE subprofiles ALTER COLUMN port SET DEFAULT 0;
UPDATE subprofiles SET port = 0 WHERE port IS NULL;
ALTER TABLE subprofiles ALTER COLUMN port SET NOT NULL;
ALTER TABLE subprofiles RENAME COLUMN authtoken TO auth_token;
ALTER TABLE subprofiles ADD FOREIGN KEY (profile_id) REFERENCES profiles(id);

COMMIT;
