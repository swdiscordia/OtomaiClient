# Protocol Extractor

Outil pour extraire et analyser le protocole Dofus depuis les fichiers dump et DLLs.

## Utilisation

### Analyse complète (recommandée)

```bash
dotnet run ../dump.cs ../ProtocolAnalysis ../DummyDll
```

Cela va :
1. Extraire les messages Protocol Buffers depuis `dump.cs`
2. Analyser les IDs de messages depuis `dump.cs`
3. Décompiler les DLLs avec ILSpy et extraire les IDs de messages

### Analyse avec ILSpy personnalisé

Si ILSpy est installé ailleurs :

```bash
dotnet run ../dump.cs ../ProtocolAnalysis ../DummyDll "C:\Program Files\ILSpy\ilspycmd.exe"
```

### Analyse uniquement depuis dump.cs

```bash
dotnet run ../dump.cs ../ProtocolAnalysis
```

## Prérequis

- **ILSpy** : Installé et accessible en ligne de commande
  - Télécharger depuis : https://github.com/icsharpcode/ILSpy/releases
  - Installer `ILSpy.CommandLine` ou utiliser `ilspycmd.exe` depuis l'installation ILSpy

## Fichiers générés

### Depuis dump.cs
- `message-registry.json` : Tous les messages Protocol Buffers
- `message-id-findings.json` : IDs de messages potentiels trouvés
- `message-id-analysis-report.md` : Rapport d'analyse
- `authentication-flow.md` : Flux d'authentification
- `protocol-documentation.md` : Documentation complète

### Depuis DLLs (ILSpy)
- `Ankama.Dofus.Protocol.Connection.cs` : Code décompilé
- `Ankama.Dofus.Protocol.Game.cs` : Code décompilé
- `ilspy-message-ids.json` : IDs trouvés dans les DLLs
- `message-id-mappings.json` : Mappings ID → Context
- `MessageIdMappings.generated.cs` : Code C# généré pour le registre

## Détection automatique d'ILSpy

L'outil cherche automatiquement ILSpy dans :
- `C:\Program Files\ILSpy\ilspycmd.exe`
- `C:\Program Files (x86)\ILSpy\ilspycmd.exe`
- `%LOCALAPPDATA%\Programs\ILSpy\ilspycmd.exe`
- PATH (si `ilspycmd.exe` est dans le PATH)

## Notes

- Les DLLs doivent être dans le répertoire `DummyDll/`
- ILSpy doit être installé pour l'analyse des DLLs
- L'analyse peut prendre plusieurs minutes pour de gros fichiers

