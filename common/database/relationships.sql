-- Cross-service foreign keys require both sides to exist.
ALTER TABLE ONLY common.arcade_chatclubs
    ADD CONSTRAINT arcade_chatclubs_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id) ON DELETE CASCADE;

ALTER TABLE ONLY common.mls_channel_players
    ADD CONSTRAINT mls_channel_players_accountid_fkey FOREIGN KEY (accountid) REFERENCES sce.mls_connections(accountid) ON DELETE CASCADE;

ALTER TABLE ONLY ea.fesl_grants
    ADD CONSTRAINT fesl_grants_token_hash_fkey FOREIGN KEY (token_hash) REFERENCES common.partner_tokens(token_hash) ON DELETE CASCADE;

ALTER TABLE ONLY gamespy.partner_accounts
    ADD CONSTRAINT partner_accounts_issuer_fkey FOREIGN KEY (issuer) REFERENCES common.partner_issuers(issuer);

ALTER TABLE ONLY public_api.catalog
    ADD CONSTRAINT catalog_game_id_fkey FOREIGN KEY (game_id) REFERENCES gamespy.games(game_id) ON DELETE CASCADE;

ALTER TABLE ONLY public_api.profile_claims
    ADD CONSTRAINT profile_claims_profile_id_fkey FOREIGN KEY (profile_id) REFERENCES gamespy.profiles(id) ON DELETE CASCADE;

ALTER TABLE ONLY public_api.profile_claims
    ADD CONSTRAINT profile_claims_subprofile_id_fkey FOREIGN KEY (subprofile_id) REFERENCES gamespy.subprofiles(id) ON DELETE CASCADE;
