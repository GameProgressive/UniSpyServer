# Game compatibility

**Historical results from the 2021 RetroSpy Wiki.** These observations refer to the earlier server. They have not been revalidated against the current Python build. See [implemented services](../protocols.md) and [GameSpy services](../gamespy-services.md) for the current feature set.

| Platform | Game | Historical status | Original notes |
| --- | --- | --- | --- |
| Windows | GameSpy Arcade | Working | Several features are missing since the emulator doesn't support all the feature of this game. |
| Windows | GameSpy 3D | Not Working | ? (needs testing with new branch) |
| Windows | Crysis 2 | Not Working | Disconnects after login (missing SAKE or Chat server) |
| Windows | Worms 3D | Not Working | Requires a working Chat server |
| Windows | Worms Forts: Under Siege | Not Working | Requires a working Chat server |
| Windows | Imperium III: Great battles of Rome | Working | Server browser and chat does not work but the game logins correctly |
| PS2 | Mortal Kombat Deception | Not working | Fails after login in |

## Reporting a new result

Include the game build, platform, server commit and separate results for authentication, server listing, joining and gameplay. Submit a [compatibility report](https://github.com/GameProgressive/UniSpyServer/issues/new/choose) with sanitized logs.
