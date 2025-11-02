using System;
using System.Collections.Generic;

namespace DofusHeadlessClient.Game
{
    /// <summary>
    /// Manages character data and state.
    /// </summary>
    public class CharacterManager
    {
        private CharacterData? _currentCharacter;

        /// <summary>
        /// Current character being played.
        /// </summary>
        public CharacterData? CurrentCharacter
        {
            get => _currentCharacter;
            set
            {
                _currentCharacter = value;
                OnCharacterChanged?.Invoke(value);
            }
        }

        /// <summary>
        /// Event fired when character changes.
        /// </summary>
        public event Action<CharacterData?>? OnCharacterChanged;

        /// <summary>
        /// Character inventory.
        /// </summary>
        public Dictionary<int, Item> Inventory { get; } = new();

        /// <summary>
        /// Character stats.
        /// </summary>
        public CharacterStats Stats { get; } = new();

        /// <summary>
        /// Update character data from server message.
        /// </summary>
        public void UpdateCharacter(CharacterData data)
        {
            CurrentCharacter = data;
        }

        /// <summary>
        /// Add or update an item in inventory.
        /// </summary>
        public void UpdateInventoryItem(int itemId, Item item)
        {
            Inventory[itemId] = item;
            OnInventoryChanged?.Invoke(itemId, item);
        }

        /// <summary>
        /// Event fired when inventory changes.
        /// </summary>
        public event Action<int, Item>? OnInventoryChanged;
    }

    /// <summary>
    /// Character data structure.
    /// </summary>
    public class CharacterData
    {
        public long Id { get; set; }
        public string Name { get; set; } = string.Empty;
        public int Level { get; set; }
        public int Experience { get; set; }
        public string Breed { get; set; } = string.Empty;
        public CharacterStats Stats { get; set; } = new();
        public Position Position { get; set; } = new();
    }

    /// <summary>
    /// Character statistics.
    /// </summary>
    public class CharacterStats
    {
        public int Life { get; set; }
        public int MaxLife { get; set; }
        public int ActionPoints { get; set; }
        public int MaxActionPoints { get; set; }
        public int MovementPoints { get; set; }
        public int MaxMovementPoints { get; set; }
        public int Strength { get; set; }
        public int Agility { get; set; }
        public int Intelligence { get; set; }
        public int Wisdom { get; set; }
        public int Vitality { get; set; }
        public int Chance { get; set; }
    }

    /// <summary>
    /// Item in inventory.
    /// </summary>
    public class Item
    {
        public int Id { get; set; }
        public int GId { get; set; }
        public int Quantity { get; set; }
        public string Name { get; set; } = string.Empty;
    }

    /// <summary>
    /// Position in game world.
    /// </summary>
    public class Position
    {
        public int MapId { get; set; }
        public int CellId { get; set; }
        public int X { get; set; }
        public int Y { get; set; }
    }
}

