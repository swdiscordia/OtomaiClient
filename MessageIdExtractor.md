# Comment identifier les IDs de messages Dofus

Il existe plusieurs méthodes pour identifier les IDs de messages dans le protocole Dofus. Voici les différentes approches :

## Méthode 1: Analyse statique du code (dump.cs)

### Recherche des constantes et enums

Les IDs de messages peuvent être définis comme des constantes ou dans un enum. Recherchez :

```bash
# Rechercher des constantes numériques
grep -E "const.*int.*=.*[0-9]{3,}" dump.cs
grep -E "enum.*Message" dump.cs
grep -i "MessageType" dump.cs
```

### Analyse des structures Protocol Buffers

Les messages Protocol Buffers ont souvent un champ `protocolId` ou équivalent :

```bash
# Rechercher protocolId dans les structures
grep -i "protocolId\|protocol.*id" dump.cs
```

### TypeDefIndex vs Message ID

⚠️ **Important**: Le `TypeDefIndex` dans le dump.cs est un index IL2CPP, **pas** un ID de message réseau. Les IDs de messages réseau sont différents.

## Méthode 2: Capture réseau (Sniffing/Interception)

### Outils recommandés

1. **Wireshark**: Capture brute du trafic réseau
2. **Fiddler/Charles Proxy**: Pour HTTP/HTTPS
3. **Mitmproxy**: Pour interception et modification
4. **Packet Sender**: Pour tester manuellement

### Procédure

1. **Capturer le trafic**
   ```bash
   # Avec Wireshark, filtrez le trafic vers les serveurs Dofus
   # Filtre: tcp.port == 443 || tcp.port == [port_game_server]
   ```

2. **Analyser le format des paquets**
   - Format Dofus: `[Length: 2 bytes][MessageId: 2 bytes][Protobuf Data]`
   - Les 2 bytes après la length sont le Message ID

3. **Corréler avec les actions**
   - Effectuer une action spécifique (ex: se déplacer)
   - Capturer le paquet correspondant
   - Extraire le Message ID des 2 bytes

### Exemple d'extraction manuelle

```python
# Structure d'un paquet Dofus
# Bytes 0-1: Length (2 bytes, little-endian)
# Bytes 2-3: Message ID (2 bytes, little-endian)  
# Bytes 4+: Protobuf data

def extract_message_id(packet_data):
    length = int.from_bytes(packet_data[0:2], 'little')
    message_id = int.from_bytes(packet_data[2:4], 'little')
    return message_id
```

## Méthode 3: Reverse Engineering des DLLs

### Outils

1. **dnSpy** ou **ILSpy**: Pour désassembler les DLLs .NET
2. **Ghidra/IDA Pro**: Pour analyser les binaires IL2CPP
3. **IL2CPPDumper**: Pour extraire les métadonnées IL2CPP

### Procédure

1. **Analyser les DLLs Protocol**
   - `Ankama.Dofus.Protocol.Connection.dll`
   - `Ankama.Dofus.Protocol.Game.dll`

2. **Chercher les mappings**
   - Lookup tables/Dictionaries qui mappent Type → ID
   - Méthodes `GetMessageId()` ou similaires
   - Constructeurs statiques qui initialisent les mappings

3. **Analyser le code IL2CPP**
   - Le fichier `script.json` contient les adresses des méthodes
   - Utiliser un décompilateur IL2CPP pour voir le code

## Méthode 4: Analyse des fichiers .proto (si disponibles)

Si vous pouvez extraire ou trouver les fichiers `.proto` originaux :

```protobuf
message HelloConnectMessage {
  option (dofus_message_id) = 1;  // ID défini dans les options
  // ...
}
```

## Méthode 5: Analyse comparative

### Comparer avec d'autres projets

- Chercher des projets open-source qui reverse-engine le protocole Dofus
- GitHub: rechercher "dofus protocol" ou "dofus reverse"
- Forums communautaires

### Analyser les logs du client

- Activer les logs détaillés du client officiel
- Chercher des traces qui montrent les IDs de messages

## Méthode 6: Hook et injection

### Utiliser un hook DLL

1. Injecter une DLL dans le processus Dofus
2. Intercepter les appels réseau
3. Logger les IDs de messages

### Utiliser un proxy local

1. Créer un proxy qui intercepte les connexions
2. Logger tous les paquets
3. Analyser les patterns

## Recommandation: Approche combinée

### Étape 1: Capture réseau initiale
```bash
# Capturer quelques actions connues
- Connexion
- Déplacement
- Chat
- Combat
```

### Étape 2: Analyse statique
```bash
# Chercher dans dump.cs
grep -i "Move\|Chat\|Fight" dump.cs | grep -i "protocol\|id\|message"
```

### Étape 3: Reverse engineering ciblé
- Analyser les méthodes qui envoient/reçoivent ces messages
- Chercher les IDs hardcodés

### Étape 4: Créer un mapping progressif

```json
{
  "messages": [
    { "id": 1, "name": "HelloConnectMessage", "source": "capture" },
    { "id": 2, "name": "AuthenticationMessage", "source": "analysis" }
  ]
}
```

## Outil automatique suggéré

Créer un outil qui :
1. Capture le trafic réseau
2. Extrait automatiquement les Message IDs
3. Tente de les corréler avec les types de messages du dump.cs
4. Génère un fichier de mapping

## Notes importantes

- ⚠️ Les IDs peuvent changer entre versions du jeu
- ⚠️ Certains messages peuvent avoir des IDs dynamiques ou calculés
- ⚠️ Le protocole peut utiliser des IDs différents pour connexion vs jeu
- ✅ Commencez par les messages de connexion (plus stables)
- ✅ Documentez chaque ID trouvé avec sa source

## Fichiers à créer

1. `MessageIdMapping.json` - Mapping ID → Type de message
2. `NetworkCaptureTool.cs` - Outil pour capturer et analyser
3. `MessageIdAnalyzer.cs` - Analyseur pour extraire les IDs du dump

