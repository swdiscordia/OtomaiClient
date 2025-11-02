# Dofus Headless Client

A complete headless client for Dofus, capable of connecting to servers, authenticating, and managing game state without a graphical interface.

## Architecture

The project is organized into several modules:

- **DofusHeadlessClient.Protocol**: Protocol buffer message definitions and registry
- **DofusHeadlessClient.Network**: Network infrastructure (TCP, TLS, codecs)
- **DofusHeadlessClient.Game**: Game logic (characters, world, combat)
- **DofusHeadlessClient**: Main client application
- **ProtocolExtractor**: Tool to extract protocol information from dump files

## Features

### Authentication
- Haapi authentication (Ankama's authentication service)
- Zaap gateway connection
- Game server connection with TLS

### Game Systems
- Character management (stats, inventory)
- World management (maps, entities)
- Movement and pathfinding
- Combat system

### Network
- DotNetty-based networking
- Protocol Buffers message serialization
- TLS/SSL encryption support
- Message routing system

## Building

```bash
dotnet build DofusHeadlessClient.sln
```

## Usage

### Running the Protocol Extractor

Extract protocol information from the dump file:

```bash
cd ProtocolExtractor
dotnet run ../dump.cs ../ProtocolAnalysis
```

This will generate:
- `message-registry.json`: All Protocol Buffer messages
- `authentication-flow.md`: Authentication flow documentation
- `protocol-documentation.md`: Complete protocol documentation

### Running the Client

```bash
cd DofusHeadlessClient
dotnet run
```

## Protocol Analysis

The protocol is extracted from the reverse-engineered dump.cs file. The extractor:
1. Identifies all Protocol Buffer messages (classes implementing `IMessage<T>`)
2. Extracts message properties and types
3. Documents the authentication flow
4. Creates a message registry for runtime use

## Project Status

This is an active development project. Current implementation status:

### Completed ✅
- ✅ Protocol extraction and documentation (ProtocolExtractor)
- ✅ Network infrastructure (TCP, TLS support, codecs)
- ✅ Authentication system (Haapi HTTP client, Zaap client structure)
- ✅ Basic game logic (CharacterManager, WorldManager, MovementManager with pathfinding)
- ✅ Combat system (FightState, CombatManager, Spell management)
- ✅ Inventory and Chat systems
- ✅ Logging infrastructure (NetworkLogger, GameLogger with hexdump)

### In Progress ⏳
- ⏳ Full protocol implementation (message ID mapping from dump analysis)
- ⏳ Complete TLS handler (needs DotNetty API adaptation)
- ⏳ Zaap protocol implementation
- ⏳ Game server connection protocol
- ⏳ Message handlers for game protocol

### Pending 📋
- 📋 DataCenter data extraction
- 📋 REST/WebSocket API for external control
- 📋 Comprehensive test suite
- 📋 Protocol message factory implementation

## Dependencies

- .NET 8.0
- DotNetty 0.7.7 (networking)
- Google.Protobuf 3.25.1 (message serialization)
- Newtonsoft.Json 13.0.3 (JSON handling)
- Serilog 3.1.1 (logging)

## License

This project is for educational purposes and reverse engineering research.

