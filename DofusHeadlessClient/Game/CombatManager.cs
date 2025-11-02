using System;
using System.Collections.Generic;
using System.Linq;

namespace DofusHeadlessClient.Game
{
    /// <summary>
    /// Manages combat state and combat-related logic.
    /// </summary>
    public class CombatManager
    {
        private FightState? _currentFight;

        /// <summary>
        /// Current fight state.
        /// </summary>
        public FightState? CurrentFight
        {
            get => _currentFight;
            set
            {
                _currentFight = value;
                OnFightStateChanged?.Invoke(value);
            }
        }

        /// <summary>
        /// Event fired when fight state changes.
        /// </summary>
        public event Action<FightState?>? OnFightStateChanged;

        /// <summary>
        /// Available spells for the character.
        /// </summary>
        public List<Spell> Spells { get; } = new();

        /// <summary>
        /// Start a new fight.
        /// </summary>
        public void StartFight(FightState fightState)
        {
            CurrentFight = fightState;
        }

        /// <summary>
        /// End the current fight.
        /// </summary>
        public void EndFight()
        {
            CurrentFight = null;
        }

        /// <summary>
        /// Check if currently in a fight.
        /// </summary>
        public bool IsInFight => CurrentFight != null;

        /// <summary>
        /// Get available spells for current turn.
        /// </summary>
        public IEnumerable<Spell> GetAvailableSpells()
        {
            if (CurrentFight == null)
                return Enumerable.Empty<Spell>();

            return Spells.Where(s => s.IsAvailable);
        }
    }

    /// <summary>
    /// Represents the state of a fight.
    /// </summary>
    public class FightState
    {
        public int FightId { get; set; }
        public List<Fighter> Fighters { get; set; } = new();
        public int CurrentTurn { get; set; }
        public long CurrentFighterId { get; set; }
        public FightType Type { get; set; }
        public MapData? Map { get; set; }
    }

    /// <summary>
    /// Fighter in a fight.
    /// </summary>
    public class Fighter
    {
        public long Id { get; set; }
        public string Name { get; set; } = string.Empty;
        public int CellId { get; set; }
        public int Life { get; set; }
        public int MaxLife { get; set; }
        public int ActionPoints { get; set; }
        public int MovementPoints { get; set; }
        public FighterTeam Team { get; set; }
    }

    /// <summary>
    /// Type of fight.
    /// </summary>
    public enum FightType
    {
        PvM,  // Player vs Monster
        PvP,  // Player vs Player
        Kolo   // Kolossium
    }

    /// <summary>
    /// Fighter team.
    /// </summary>
    public enum FighterTeam
    {
        Challenger,
        Defender
    }

    /// <summary>
    /// Spell available in combat.
    /// </summary>
    public class Spell
    {
        public int Id { get; set; }
        public string Name { get; set; } = string.Empty;
        public int Level { get; set; }
        public int ApCost { get; set; }
        public bool IsAvailable { get; set; }
        public int MinRange { get; set; }
        public int MaxRange { get; set; }
    }
}

