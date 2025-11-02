# Dofus Authentication Flow

## Overview
The Dofus authentication process consists of three distinct phases, each handling a different aspect of the connection.

## Phase 1: Haapi Authentication

### Purpose
Obtain an authentication ticket from Ankama's authentication servers.

### Components
- **HaapiAnkama**: General Ankama authentication service
- **HaapiDofus**: Dofus-specific authentication extensions

### Process
1. Client sends credentials (username/password) to Haapi API
2. Server validates credentials
3. Server returns authentication ticket/token
4. Client stores ticket for next phase

### Endpoints
- Base URL: `https://haapi.ankama.com`
- Authentication endpoint: `/login` (POST)
- Ticket validation: `/token` (GET)

### Response Format
```json
{
  "token": "authentication_token_here",
  "expires": "timestamp"
}
```

## Phase 2: Zaap Connection

### Purpose
Connect to the game server gateway (Zaap) which acts as a proxy between the client and game servers.

### Components
- **ZaapClient.dll**: Zaap protocol implementation
- WebSocket or TCP connection to Zaap server

### Process
1. Client connects to Zaap server (WebSocket/TCP)
2. Client sends Haapi authentication ticket
3. Zaap validates ticket with Haapi service
4. Zaap returns:
   - Game server address (IP:Port)
   - Session ticket for game server
   - Character list (if applicable)

### Protocol
- Uses Protocol Buffers for message serialization
- Messages wrapped in Frame structure
- TLS/SSL encryption may be required

## Phase 3: Game Server Connection

### Purpose
Establish a game session with the actual game server.

### Components
- **Connection Protocol**: `Ankama.Dofus.Protocol.Connection.dll`
- **Game Protocol**: `Ankama.Dofus.Protocol.Game.dll`
- **TLS/DTLS**: BouncyCastle for encrypted connections
- **DotNetty**: Network transport layer

### Process

#### Step 1: TLS Handshake
1. Client initiates TLS connection to game server
2. Server presents certificate
3. Client validates certificate
4. TLS session established

#### Step 2: Connection Handshake
1. Client sends `HelloConnectMessage`
2. Server responds with server information
3. Protocol version negotiation

#### Step 3: Authentication
1. Client sends authentication message with:
   - Zaap session ticket
   - Character selection (if multiple characters)
2. Server validates session ticket
3. Server returns:
   - Character data
   - Game world state
   - Initial game messages

#### Step 4: Game Entry
1. Client requests to enter game world
2. Server sends map data
3. Server sends entities on map
4. Client is now in-game

## Network Protocol Details

### Message Format
```
[Length: 2 bytes][MessageId: 2 bytes][Protobuf Data: N bytes]
```

### Message Types
- **Commands (Cmd)**: Client → Server
  - Authentication commands
  - Game actions (move, attack, etc.)
  - Character management
  
- **Events (Evt)**: Server → Client
  - Authentication responses
  - Game state updates
  - Notifications

- **Data Structures**: Shared types
  - Character information
  - Map data
  - Entity definitions

### Encryption
- **TLS 1.2+**: For game server connections
- **DTLS**: Alternative for UDP-based connections
- Certificate validation required

### Heartbeat
- Client must send periodic heartbeat messages
- Interval: ~30 seconds (typical)
- Missing heartbeats result in disconnection

## Error Handling

### Authentication Failures
- Invalid credentials → Retry with new credentials
- Expired ticket → Re-authenticate via Haapi
- Invalid session → Restart from Phase 1

### Connection Failures
- Network errors → Retry connection
- Server unavailable → Queue and retry
- TLS errors → Validate certificate and retry

## Implementation Notes

1. **Token Management**: Store tokens securely, handle expiration
2. **Reconnection**: Implement automatic reconnection logic
3. **Message Queuing**: Queue messages during reconnection
4. **State Management**: Track current phase and handle transitions
5. **Error Recovery**: Implement retry logic with exponential backoff

