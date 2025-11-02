using Serilog;

namespace DofusHeadlessClient.Logging
{
    /// <summary>
    /// Logger for game-related events.
    /// </summary>
    public static class GameLogger
    {
        private static readonly ILogger _logger = Log.ForContext("SourceContext", "Game");

        /// <summary>
        /// Log character event.
        /// </summary>
        public static void LogCharacterEvent(string eventName, params object[] args)
        {
            _logger.Information($"Character: {eventName}", args);
        }

        /// <summary>
        /// Log world event.
        /// </summary>
        public static void LogWorldEvent(string eventName, params object[] args)
        {
            _logger.Information($"World: {eventName}", args);
        }

        /// <summary>
        /// Log combat event.
        /// </summary>
        public static void LogCombatEvent(string eventName, params object[] args)
        {
            _logger.Information($"Combat: {eventName}", args);
        }

        /// <summary>
        /// Log chat message.
        /// </summary>
        public static void LogChat(string channel, string sender, string message)
        {
            _logger.Information("[{Channel}] {Sender}: {Message}", channel, sender, message);
        }
    }
}

