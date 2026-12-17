# Connecting to a server

Choose a deployment you control or trust. Check the game's platform, release, required services and the server's published TCP and UDP ports. The addresses from the original RetroSpy guide are historical and are omitted here.

| Setup | What to configure |
| --- | --- |
| Game with an endpoint setting | Set the service hostname and port in the game's supported configuration. |
| Controlled test network | Have the network administrator map the title's service hostnames to your frontend through local DNS. |
| Single development device | Use temporary hosts entries for the exact hostnames you control. Record and undo the entries after testing. |
| GameSpy behind NAT | Review the [QUIC adapter guide](../quic-relay.md) for negotiation and gameplay traffic. |

Point games at the protocol listener. Keep the backend REST API private. For TLS, check [listener policy](../tls.md) and client compatibility before testing login. Leave certificate verification enabled.

## Troubleshooting

1. Confirm the hostname resolves to the intended listener from the player's device.
2. Check that the correct protocol is online and the advertised port matches [configuration](../configuration.md).
3. Test login, server discovery and joining separately. A successful login alone does not establish gameplay compatibility.
4. When reporting failures, include the title, platform, build, server revision and failing step. Remove tokens, passwords and personal data.
