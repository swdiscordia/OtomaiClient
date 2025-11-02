# Extraction des Protobuf Messages depuis Frida Dump

## Problème identifié

Le dump Frida actuel a des limitations qui empêchent d'extraire les protobuf messages exactement comme les projets référencés ([LuaxY/dofus-unity-protocol-builder](https://github.com/LuaxY/dofus-unity-protocol-builder), [BlueDream145/AmaknaCore-ProtocolBuilder](https://github.com/BlueDream145/AmaknaCore-ProtocolBuilder), [ModulX/dofus-unity-proto](https://github.com/ModulX/dofus-unity-proto)) :

### Limitations du dump Frida :

1. **Noms de méthodes vides** : `il2cpp_method_get_name` retourne des chaînes vides pour les méthodes obfusquées
   - Les méthodes `get_PropertyName()` et `set_PropertyName()` ne peuvent pas être identifiées
   
2. **Constantes sans valeurs** : Les valeurs des constantes (field numbers) sont `null` car l'extraction a été désactivée pour éviter les timeouts

3. **Champs incomplets** : Les champs privés qui backent les propriétés ne sont pas tous extraits

### Différence avec les projets référencés

Les projets référencés travaillent depuis du **code C# décompilé** (via Il2CppDumper + ILSpy) et utilisent des regex pour extraire :
```csharp
public sealed class MessageName : IMessage<MessageName>
{
    public Type PropertyName { get; set; }
    public const int PropertyNameFieldNumber = 1;
}
```

En IL2CPP runtime (Frida), les propriétés deviennent des méthodes compilées, et les noms sont obfusqués.

## Solutions possibles

### Option 1 : Utiliser un décompilateur IL2CPP (Recommandé)

Utiliser la même approche que les projets référencés :
1. Utiliser **Il2CppDumper** pour extraire les métadonnées IL2CPP
2. Utiliser **ILSpy** ou **dnSpy** pour décompiler les DLLs
3. Parser le code C# décompilé avec des regex (comme dans les projets référencés)

C'est l'approche la plus fiable et qui donne les meilleurs résultats.

### Option 2 : Améliorer l'extraction Frida

1. **Réactiver l'extraction des constantes** avec `il2cpp_field_static_get_value` (actuellement désactivée)
2. **Utiliser d'autres fonctions IL2CPP** pour extraire les noms de méthodes
3. **Extraire depuis les champs** au lieu des méthodes get_/set_

### Option 3 : Utiliser les projets existants

Les projets référencés fonctionnent déjà. Vous pouvez :
- Utiliser directement leurs outils
- Adapter leur code pour votre cas d'usage
- Utiliser leurs outputs comme référence

## Scripts disponibles

- `extract_protos_from_fields.py` : Extrait les messages protobuf depuis les champs et constantes disponibles
- `fix_dump_extraction.py` : Version améliorée qui utilise l'interface IMessage
- `inspect_dump_class.py` : Inspecte une classe spécifique pour comprendre sa structure

## Résultat actuel

Le dump extrait **195 messages protobuf** identifiés via l'interface `IMessage`, mais :
- ❌ Pas de propriétés extraites (noms de méthodes vides)
- ❌ Pas de field numbers (valeurs de constantes non extraites)
- ✅ Messages identifiés correctement via `IMessage` interface

## Prochaines étapes recommandées

1. **Utiliser Il2CppDumper** pour obtenir les DLLs décompilées
2. **Utiliser ILSpy** pour décompiler en C#
3. **Adapter le code des projets référencés** pour parser le code C# décompilé
4. Cela donnera les mêmes résultats que les projets référencés

