using System;
using System.Collections.Generic;

namespace DofusHeadlessClient.Game
{
    /// <summary>
    /// Manages the game world state including maps and entities.
    /// </summary>
    public class WorldManager
    {
        private readonly Dictionary<int, MapData> _maps = new();
        private readonly Dictionary<long, Entity> _entities = new();
        private MapData? _currentMap;

        /// <summary>
        /// Current map the character is on.
        /// </summary>
        public MapData? CurrentMap
        {
            get => _currentMap;
            set
            {
                _currentMap = value;
                if (value != null)
                {
                    _maps[value.Id] = value;
                }
                OnMapChanged?.Invoke(value);
            }
        }

        /// <summary>
        /// Event fired when map changes.
        /// </summary>
        public event Action<MapData?>? OnMapChanged;

        /// <summary>
        /// Get or create a map.
        /// </summary>
        public MapData GetMap(int mapId)
        {
            if (!_maps.TryGetValue(mapId, out var map))
            {
                map = new MapData { Id = mapId };
                _maps[mapId] = map;
            }
            return map;
        }

        /// <summary>
        /// Add or update an entity on the map.
        /// </summary>
        public void UpdateEntity(Entity entity)
        {
            _entities[entity.Id] = entity;
            OnEntityUpdated?.Invoke(entity);
        }

        /// <summary>
        /// Remove an entity.
        /// </summary>
        public void RemoveEntity(long entityId)
        {
            if (_entities.Remove(entityId))
            {
                OnEntityRemoved?.Invoke(entityId);
            }
        }

        /// <summary>
        /// Get all entities on the current map.
        /// </summary>
        public IEnumerable<Entity> GetEntitiesOnMap(int mapId)
        {
            foreach (var entity in _entities.Values)
            {
                if (entity.MapId == mapId)
                {
                    yield return entity;
                }
            }
        }

        /// <summary>
        /// Event fired when an entity is updated.
        /// </summary>
        public event Action<Entity>? OnEntityUpdated;

        /// <summary>
        /// Event fired when an entity is removed.
        /// </summary>
        public event Action<long>? OnEntityRemoved;
    }

    /// <summary>
    /// Map data structure.
    /// </summary>
    public class MapData
    {
        public int Id { get; set; }
        public int Width { get; set; }
        public int Height { get; set; }
        public int[] Cells { get; set; } = Array.Empty<int>();
        public Dictionary<int, bool> WalkableCells { get; set; } = new();
    }

    /// <summary>
    /// Entity on the map (player, monster, NPC, etc.).
    /// </summary>
    public class Entity
    {
        public long Id { get; set; }
        public int MapId { get; set; }
        public int CellId { get; set; }
        public EntityType Type { get; set; }
        public string Name { get; set; } = string.Empty;
        public int Level { get; set; }
    }

    /// <summary>
    /// Type of entity.
    /// </summary>
    public enum EntityType
    {
        Player,
        Monster,
        Npc,
        Resource,
        InteractiveObject
    }
}

