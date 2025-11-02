<!-- 7b88114e-66b0-4924-9b17-b61d1e3692e9 e45053bc-89f9-4859-9cbb-37af4cf45418 -->
# Plan : Extraction complète des Protobuf Messages depuis IL2CPP Runtime

## Compréhension validée

Après analyse des projets référencés et du code décompilé :

1. **Les projets référencés travaillent depuis du code C# décompilé**, pas depuis IL2CPP runtime directement
2. **Ils utilisent des regex** pour extraire : `public Type PropertyName { get; set; }`
3. **En IL2CPP compilé**, les propriétés C# deviennent des **méthodes** : `get_PropertyName()` et `set_PropertyName()`
4. **Les field numbers** sont des constantes : `public const int emdb = 1;` (en IL2CPP : static fields avec valeurs)

## Ce que nous devons faire depuis IL2CPP Runtime

Puisque nous travaillons depuis IL2CPP runtime (pas code décompilé), nous devons :

1. Identifier les **méthodes get_/set_** qui forment des propriétés
2. Extraire le **type de retour** des getters
3. Extraire les **constantes statiques** (field numbers) depuis les static fields

## Implémentation

### Étape 1 : Identifier les propriétés depuis les méthodes get/set

**Fichier :** `Frida/dump_dofus_native.py`

- **Pendant l'extraction des méthodes :**
  - Détecter les méthodes qui commencent par `get_` ou `set_`
  - Grouper les paires `get_PropertyName` + `set_PropertyName` en une propriété
  - Le nom de la propriété = nom de la méthode sans `get_` ou `set_`

- **Extraire le type de retour :**
  - Utiliser `il2cpp_method_get_return_type` pour obtenir le type de retour du getter
  - Utiliser `il2cpp_type_get_name` pour obtenir le nom du type
  - Stocker dans `properties` (pas `fields`)

- **Structure :**
```javascript
properties: [
  {
    name: "fgxs",           // extrait depuis get_fgxs / set_fgxs
    type: "kom",            // type de retour du getter
    getter: "get_fgxs",
    setter: "set_fgxs",
    fieldNumber: null       // sera rempli à l'étape 2
  }
]
```


### Étape 2 : Extraire les field numbers depuis les constantes statiques

**Fichier :** `Frida/dump_dofus_native.py`

- **Fonctions IL2CPP nécessaires :**
  - `il2cpp_class_get_fields` (déjà utilisé)
  - `il2cpp_field_get_flags` (déjà dans la liste)
  - `il2cpp_field_static_get_value` ou équivalent (à ajouter)
  - `il2cpp_field_get_type` (déjà utilisé)
  - `il2cpp_type_get_type` (pour vérifier si c'est un int)

- **Détection des constantes :**
  - Pour chaque field de la classe :
    - Vérifier les flags : `FIELD_ATTRIBUTE_STATIC | FIELD_ATTRIBUTE_LITERAL | FIELD_ATTRIBUTE_HAS_DEFAULT`
    - Vérifier que le type est `int` ou `int32`
    - Lire la valeur avec `il2cpp_field_static_get_value`
    - Stocker dans `fieldNumbers: { "fieldName": value }`

- **Mapping field numbers → propriétés :**
  - Les constantes obfusquées (ex: `emdb = 1`) ne correspondent pas directement aux noms de propriétés obfusquées
  - Il faut utiliser l'ordre ou d'autres indices pour mapper
  - Alternative : stocker toutes les constantes et laisser l'analyse post-dump faire le mapping

### Étape 3 : Mettre à jour la structure de sortie

**Fichier :** `Frida/dump_dofus_native.py`

- **Structure de classe :**
```javascript
{
  name: "kok",
  namespace: "",
  methods: [...],
  fields: [...],           // fields privés (garder pour référence)
  properties: [...],       // NOUVEAU: propriétés publiques get/set
  fieldNumbers: {...},     // NOUVEAU: toutes les constantes int trouvées
  constants: [...],        // NOUVEAU: liste des constantes avec nom/valeur
  interfaces: [...],
  isObfuscated: true,
  isProtocolAssembly: true,
  isProtobufMessage: true
}
```


### Étape 4 : Mettre à jour l'analyseur

**Fichier :** `Frida/analyze_protobuf_messages.py`

- Utiliser `properties` au lieu de `fields` pour les messages protobuf
- Mapper les field numbers aux propriétés (par ordre ou pattern)
- Format de sortie identique à `message-registry.json` :
```json
{
  "TypeName": "kok",
  "Namespace": "",
  "FullName": "kok",
  "Properties": [
    {
      "Type": "kom",
      "Name": "fgxs",
      "FieldNumber": 1
    }
  ],
  "IsCommand": false,
  "IsEvent": false,
  "IsData": true
}
```


## Points critiques

1. **Les noms sont obfusqués** : `fgxs`, `emdb`, etc. - on ne peut pas faire de mapping direct nom → field number
2. **L'ordre peut aider** : les constantes sont souvent dans l'ordre des propriétés
3. **Pattern à chercher** : `const int fieldNumber = X` où X correspond à l'index de la propriété

## Fonctions IL2CPP à ajouter

- `il2cpp_method_get_return_type` - pour le type de propriété
- `il2cpp_field_static_get_value` - pour lire les constantes
- `il2cpp_type_get_type` - pour vérifier le type (int, etc.)

### To-dos

- [ ] Identifier et extraire les propriétés depuis les méthodes get_/set_ (grouper les paires, extraire le type de retour)
- [ ] Ajouter il2cpp_method_get_return_type pour extraire les types de propriétés
- [ ] Extraire les field numbers depuis les constantes IL2CPP (static fields avec valeurs)
- [ ] Ajouter il2cpp_field_static_get_value et fonctions nécessaires pour lire les constantes
- [ ] Mapper les field numbers aux propriétés correspondantes (pattern: PropertyNameFieldNumber)
- [ ] Modifier la structure de sortie pour inclure properties et fieldNumbers au lieu de fields
- [ ] Mettre à jour analyze_protobuf_messages.py pour utiliser properties et inclure field numbers
- [ ] bien manager la structure de nos dossier a la generations Connection et Game
- [ ] Prend exemple sur https://github.com/ModulX/dofus-unity-proto/tree/main pour t'aider 