using System;
using System.Collections.Generic;
using System.Linq;

namespace DofusHeadlessClient.Game
{
    /// <summary>
    /// Manages character inventory and items.
    /// </summary>
    public class InventoryManager
    {
        private readonly Dictionary<int, ItemStack> _inventory = new();
        private readonly Dictionary<int, ItemStack> _equipment = new();

        /// <summary>
        /// Get item from inventory by ID.
        /// </summary>
        public ItemStack? GetItem(int itemId)
        {
            return _inventory.TryGetValue(itemId, out var item) ? item : null;
        }

        /// <summary>
        /// Add item to inventory.
        /// </summary>
        public void AddItem(ItemStack item)
        {
            if (_inventory.TryGetValue(item.ItemId, out var existing))
            {
                existing.Quantity += item.Quantity;
            }
            else
            {
                _inventory[item.ItemId] = item;
            }

            OnInventoryChanged?.Invoke(item);
        }

        /// <summary>
        /// Remove item from inventory.
        /// </summary>
        public bool RemoveItem(int itemId, int quantity = 1)
        {
            if (!_inventory.TryGetValue(itemId, out var item))
                return false;

            if (item.Quantity <= quantity)
            {
                _inventory.Remove(itemId);
            }
            else
            {
                item.Quantity -= quantity;
            }

            OnInventoryChanged?.Invoke(item);
            return true;
        }

        /// <summary>
        /// Get all items in inventory.
        /// </summary>
        public IEnumerable<ItemStack> GetAllItems()
        {
            return _inventory.Values;
        }

        /// <summary>
        /// Equip an item.
        /// </summary>
        public bool EquipItem(int itemId, int position)
        {
            if (!_inventory.TryGetValue(itemId, out var item))
                return false;

            _equipment[position] = item;
            OnEquipmentChanged?.Invoke(position, item);
            return true;
        }

        /// <summary>
        /// Unequip an item.
        /// </summary>
        public bool UnequipItem(int position)
        {
            if (_equipment.Remove(position))
            {
                OnEquipmentChanged?.Invoke(position, null);
                return true;
            }
            return false;
        }

        /// <summary>
        /// Get equipped item at position.
        /// </summary>
        public ItemStack? GetEquippedItem(int position)
        {
            return _equipment.TryGetValue(position, out var item) ? item : null;
        }

        /// <summary>
        /// Event fired when inventory changes.
        /// </summary>
        public event Action<ItemStack>? OnInventoryChanged;

        /// <summary>
        /// Event fired when equipment changes.
        /// </summary>
        public event Action<int, ItemStack?>? OnEquipmentChanged;
    }

    /// <summary>
    /// Stack of items in inventory.
    /// </summary>
    public class ItemStack
    {
        public int ItemId { get; set; }
        public int GId { get; set; }
        public int Quantity { get; set; }
        public string Name { get; set; } = string.Empty;
        public ItemType Type { get; set; }
        public int Level { get; set; }
        public Dictionary<string, object> Properties { get; set; } = new();
    }

    /// <summary>
    /// Item type.
    /// </summary>
    public enum ItemType
    {
        Weapon,
        Armor,
        Accessory,
        Consumable,
        Resource,
        Quest,
        Other
    }
}

