"""Static SVML templates from the UniSpy Warhawk profile."""

BOOT = (
    '<?xml version="1.0" encoding="UTF-8"?> \r\n'
    "<SVML>\r\n"
    '    <SET name="IP" IPAddress="{ip}" />    \r\n'
    '    <DATA dataType="URI" name="entryURI" value="{base}account/Account_Login.jsp" />\r\n'
    '    <DATA dataType="URI" name="homeURI" value="{base}home.jsp" />\r\n'
    '    <DATA dataType="DATA" name="loginEncryptedURI" value="{base}account/Account_Encrypted_Login_Submit.jsp" />    \r\n'
    '    <DATA dataType="DATA" name="createGameURI" value="{base}game/Game_Create.jsp?gameMode=%d" />\r\n'
    '    <DATA dataType="DATA" name="createGameSubmitURI" value="{base}game/Game_Create_Submit.jsp" />\r\n'
    '    <DATA dataType="DATA" name="finishGameURI" value="{base}game/Game_Finish_Submit.jsp" />\r\n'
    '    <DATA dataType="DATA" name="gamePostBinaryStatsURI" value="{base}game/Game_PostBinaryStats_Submit.jsp" />\r\n'
    '    <DATA dataType="DATA" name="createGamePlayerURI" value="{base}game/Game_Create_Player_Submit.jsp?SVOGameID=%d&amp;playerSide=%d" />\r\n'
    '    <DATA dataType="URI" name="mediusAccountLoginURL" value="{base}medius/Medius_Account_Login.jsp" />\r\n'
    '    <DATA dataType="URI" name="mediusAccountCreateURL" value="{base}medius/Medius_Account_Create.jsp" />\r\n'
    '    <DATA dataType="URI" name="mediusLobbyListURL" value="{base}medius/Medius_Lobby_List.jsp" />\r\n'
    '    <DATA dataType="URI" name="mediusChatLobbyURL" value="{base}medius/Medius_Chat_Lobby.jsp" />  \r\n'
    '    <DATA dataType="URI" name="mediusChallengePopupURL" value="{base}medius/Medius_Challenge_Popup.jsp" />\r\n'
    '    <DATA dataType="URI" name="mediusAcceptPopupURL" value="{base}medius/Medius_Accept_Popup.jsp" />\r\n'
    '    <DATA dataType="DATA" name="tickerStrURL" value="{base}ticker/TickerStr.jsp" />\r\n'
    '    <DATA dataType="URI" name="tourLaunchPopupURI" value="{base}tourney/Tourney_AutoLaunch.jsp" /> \r\n'
    '    <DATA dataType="DATA" name="tourDataURI" value="{base}tourney/Tourney_CheckIn.jsp" />\r\n'
    '    <DATA dataType="DATA" name="teamTourneyMatchDataURI" value="{base}teamtourney/TeamTourney_MatchData.jsp?teamTourID=%d" />\r\n'
    '    <DATA dataType="DATA" name="teamTourneyForfeitURI" value="{base}teamtourney/TeamTourney_ForfeitTeam_Submit.jsp?teamTourTeamID=%d&amp;teamTourBracketID=%d&amp;teamTourID=%d" />\r\n'
    '    <DATA dataType="DATA" name="tourForfeitURI" value="{base}tourney/Tourney_Forfeit_Submit.jsp" />\r\n'
    '    <DATA dataType="DATA" name="getLadderMatchDataURI" value="{base}ladder/Ladder_GetMatchData.jsp?ladderMatchID=%d" />\r\n'
    '    <DATA dataType="DATA" name="getForfeitLadderMatchURI" value="{base}ladder/Ladder_Forfeit_Submit.jsp?ladderMatchID=%d&amp;clanID=%d" />\r\n'
    '    <DATA dataType="DATA" name="downloadPatch" value="{base}download/patchDownload.jsp" />\r\n'
    '    <DATA dataType="DATA" name="playerStatsURI" value="{base}stats/Stats_GetPlayerStats.jsp?PlayerID=%d&amp;gameMode=%d" />\r\n'
    '    <DATA dataType="DATA" name="playerProfileURI" value="{base}profile/Profile_GetPlayerProfile.jsp?PlayerID=%d" />\r\n'
    '    <DATA dataType="DATA" name="rankInfoURI" value="{base}stats/Stats_CareerRankInfo.jsp?playerList="  /> \r\n'
    '    <DATA dataType="URI" name="downloadVerificationURI" value="{base}commerce/Commerce_VerifySubmit.jsp" />\r\n'
    '    <DATA dataType="DATA" name="purchaseListURI" value="{base}commerce/Commerce_PurchaseList.jsp?categoryID=default" />\r\n'
    '    <DATA dataType="DATA" name="createVerifiedFileGameURI" value="{base}commerce/Commerce_GameCreatorFileVerification.jsp?fileList=$1&amp;userPassword=$2&amp;spectatorPassword=$3" />\r\n'
    '    <DATA dataType="DATA" name="joinVerifiedFileGameURI" value="{base}commerce/Commerce_GameJoinerFileVerification.jsp?fileList=$1&amp;userPassword=$2&amp;ticket=$3" />\r\n'
    '    <DATA dataType="DATA" name="spectateVerifiedFileGameURI" value="{base}commerce/Commerce_GameSpectatorFileVerification.jsp?fileList=$1&amp;spectatorPassword=$2&amp;ticket=$3" />\r\n'
    '    <DATA dataType="DATA" name="TicketLoginURI" value="{base}account/SP_Login_Submit.jsp" />\r\n'
    '    <DATA dataType="DATA" name="SetIgnoreListURI" value="{base}account/SP_UpdateIgnoreList_Submit.jsp" />\r\n'
    '    <DATA dataType="DATA" name="SetUniversePasswordURI" value="{base}account/SP_SetPassword_Submit.jsp" />\r\n'
    "    \r\n"
    '    <DATA dataType="DATA" name="fileServicesGetMetaDataURI" value="{base}fileservices/FileServices_MetaData.jsp">\r\n'
    "          <ServerParams>\r\n"
    '                        <Param name="fileID" type="integer" />\r\n'
    '                        <Param name="fileNameBeginsWith" type="string" />\r\n'
    '                        <Param name="fileMetaDataKey" type="string" />\r\n'
    "          </ServerParams>\r\n"
    "    </DATA>\r\n"
    '    <DATA dataType="DATA" name="fileServicesUpdateMetaDataURI" value="{base}fileservices/FileServices_UpdateMetaData.jsp">\r\n'
    "          <ServerParams>\r\n"
    '                        <Param name="fileID" type="integer" />\r\n'
    '                        <Param name="fileNameBeginsWith" type="string" />\r\n'
    '                        <Param name="fileMetaDataKey" type="string" />\r\n'
    '                        <Param name="fileMetaDataValue" type="string" />  \r\n'
    "          </ServerParams>\r\n"
    "    </DATA> \r\n"
    '    <DATA dataType="URI" name="fileServicesStatusURI" value="{base}fileservices/FileServices_Status.jsp"> \r\n'
    "          <ServerParams>\r\n"
    '                        <Param name="statusCode" type="integer" />\r\n'
    "          </ServerParams>\r\n"
    "    </DATA>\r\n"
    '    <DATA dataType="DATA" name="fileServicesUploadServletURI" value="{base}fileservices/UploadFileServlet"> \r\n'
    "          <ServerParams>\r\n"
    '                        <Param name="fileNameBeginsWith" type="string" />\r\n'
    '                        <Param name="fileDescription" type="string" />\r\n'
    '                        <Param name="filePermission" type="integer" />  \r\n'
    "          </ServerParams>\r\n"
    "    </DATA>\r\n"
    '    <DATA dataType="DATA" name="fileServicesDownloadServletURI" value="{base}fileservices/DownloadFileServlet"> \r\n'
    "          <ServerParams>\r\n"
    '                        <Param name="fileID" type="integer" />\r\n'
    '                        <Param name="fileNameBeginsWith" type="string" />\r\n'
    "          </ServerParams>\r\n"
    "    </DATA>\r\n"
    "    \r\n"
    "    \r\n"
    '    <DATA dataType="DATA" name="awardInsertURI" value="{base}awards/Awards_Insert_Submit.jsp?awardID=%d" /> \r\n'
    '    <DATA dataType="DATA" name="gameeventsEventInfoURI" value="{base}gameevents/GameEvents_EventInfo.jsp?eventID=%d" /> \r\n'
    '    <DATA dataType="DATA" name="spUpdateTicketURI" value="{base}account/SP_UpdateTicket.jsp" />\r\n'
    '    <DATA dataType="URI" name="vulgarityFilterURI" value="{base}filter/VulgarityFilter.jsp">\r\n'
    "          <ServerParams>\r\n"
    '              <Param name="text" type="string" />\r\n'
    "          </ServerParams>\r\n"
    "    </DATA>\r\n"
    '    <DATA dataType="DATA" name="fileMetadata" value="{base}commerce/Commerce_FileMetadata.jsp"/>\r\n'
    '    <DATA dataType="DATA" name="drmSignatureURI" value="{base}commerce/Commerce_BufferedSignature.jsp"/>\r\n'
    "    \r\n"
    '    <DATA dataType="URI" name="blankSVMLURI" value="{base}test/Test_BlankSVML.jsp" /> \r\n'
    '    <DATA dataType="URI" name="blankXMLURI" value="{base}test/Test_BlankXML.jsp"/>\r\n'
    '    <DATA dataType="URI" name="statsBlobDownloadURI" value="{base}stats/Stats_BinaryStatsDownload_Submit.jsp" >\r\n'
    "         <ServerParams>\r\n"
    '            <Param name="gameMode" type="integer" />\r\n'
    '            <Param name="accountID" type="integer" />\r\n'
    '            <Param name="blobType" type="integer" />\r\n'
    '            <Param name="start" type="integer" optional="true" />\r\n'
    '            <Param name="length" type="integer" optional="true" />\r\n'
    "        </ServerParams>\r\n"
    "    </DATA>\r\n"
    "    \r\n"
    '    <DATA dataType="DATA" name="careerLeaderboardURI" value="{base}stats/Stats_CareerLeaderboard.jsp"> \r\n'
    "          <ServerParams>\r\n"
    '            <Param name="gameMode" type="integer" />\r\n'
    '            <Param name="start" type="integer" />\r\n'
    '            <Param name="end" type="integer" />\r\n'
    '            <Param name="statsStart" type="integer" />\r\n'
    '            <Param name="statsEnd" type="integer" />\r\n'
    '            <Param name="sortCol" type="integer" />\r\n'
    '            <Param name="sortOrder" type="integer" />\r\n'
    "          </ServerParams>\r\n"
    "    </DATA>\r\n"
    '    <DATA dataType="URI" name="PSNGameLongDescriptionURI" value="{base}ilovesony/" />\r\n'
    "    \r\n"
    '    <DATA dataType="DATA" name="heartbeatURI" value="{base}heartbeat/heartbeat.jsp" />\r\n'
    "    \r\n"
    '    <BROWSER_INIT name="init" />\r\n'
    "</SVML>"
)

LOGIN_PAGE = (
    '<?xml version="1.0" encoding="UTF-8"?> \r\n'
    "<SVML>       \r\n"
    "\r\n"
    '    <TEXT name="text" x="320" y="30" align="center" \r\n'
    '     class="TEXT1">LOGIN</TEXT>\r\n'
    "             \r\n"
    '    <RECTANGLE name="rect" x="70" y="70" width="500" height="225" zValue="200000.0"\r\n'
    '     class="RECT1"/> \r\n'
    "     \r\n"
    '    <TEXT name="text" x="320" y="50" align="center" class="TEXT2"></TEXT>\r\n'
    "    \r\n"
    '    <FORM name="form1" action="{base}account/Account_Login_Submit.jsp" method="POST">\r\n'
    "        \r\n"
    '        <TEXT name="text" x="315" y="105" align="right" class="TEXT3">USER NAME:</TEXT>\r\n'
    "        \r\n"
    '        <INPUT type="text" x="320" y="100" width="200" \r\n'
    '            name="userName" \r\n'
    '            maxLength="16" \r\n'
    '            value=""            \r\n'
    '            class="INPUT1" height="25" selectable="default"/>            \r\n'
    '        <TEXT name="text" x="315" y="145" align="right" class="TEXT3">PASSWORD:</TEXT>\r\n'
    "        \r\n"
    '        <INPUT type="password" x="320" y="140" width="200" height="25" \r\n'
    '         name="passWord" \r\n'
    '         maxLength="16"\r\n'
    '         value=""                  \r\n'
    '         class="INPUT1" selectable="true" down="submit1"/>         \r\n'
    '        <INPUT type="submit" name="submit1" value="LOGIN" x="275" y="180" width="100" height="25"\r\n'
    '         fontSize="12" class="SUBMIT1" />\r\n'
    "        \r\n"
    "    </FORM>\r\n"
    "    \r\n"
    '    <TEXT name="text" x="325" y="325" align="center" \r\n'
    '     class="TEXT1">IP Address = {ip}</TEXT>\r\n'
    "     \r\n"
    "    </SVML>"
)

LOGIN = (
    '<?xml version="1.0" encoding="utf-8"?>\r\n'
    "<SVML>\r\n"
    "\t<Login>\r\n"
    "\t\t<status>\r\n"
    "\t\t\t<message>ACCT_LOGIN_SUCCESS</message>\r\n"
    "\t\t</status>\r\n"
    "\t\t<userName>{name}</userName>\r\n"
    "\t\t<maxLength>{length}</maxLength>\r\n"
    "\t\t<accountID>{account_id}</accountID>\r\n"
    "\t</Login>\r\n"
    "</SVML>"
)

SP_LOGIN = (
    '<?xml version="1.0" encoding="UTF-8"?>\r\n'
    "<XML>\r\n"
    "    <SP_Login>\r\n"
    "        <status>\r\n"
    "            <id>20600</id>\r\n"
    "            <message>ACCT_LOGIN_SUCCESS</message>\r\n"
    "        </status>\r\n"
    "       <accountID>{account_id}</accountID>\r\n"
    "        <userContext>0</userContext>\r\n"
    "    </SP_Login>\r\n"
    "</XML>"
)
