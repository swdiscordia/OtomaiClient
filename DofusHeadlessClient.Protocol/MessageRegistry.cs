using System;
using System.Collections.Generic;
using System.Linq;
using Google.Protobuf;
using Google.Protobuf.Reflection;

namespace DofusHeadlessClient.Protocol
{
    /// <summary>
    /// Central registry for mapping message IDs to message types.
    /// This registry is populated from protocol analysis.
    /// </summary>
    public static class MessageRegistry
    {
        private static readonly Dictionary<int, Type> _messageTypes = new();
        private static readonly Dictionary<Type, int> _messageIds = new();
        private static readonly Dictionary<string, Type> _messageNames = new(StringComparer.OrdinalIgnoreCase);

        /// <summary>
        /// Register a message type with its ID and name.
        /// </summary>
        public static void Register<T>(int messageId, string messageName) where T : IMessage, new()
        {
            var type = typeof(T);
            _messageTypes[messageId] = type;
            _messageIds[type] = messageId;
            _messageNames[messageName] = type;
        }

        /// <summary>
        /// Get the message type for a given message ID.
        /// </summary>
        public static Type? GetMessageType(int messageId)
        {
            return _messageTypes.TryGetValue(messageId, out var type) ? type : null;
        }

        /// <summary>
        /// Get the message ID for a given message type.
        /// </summary>
        public static int? GetMessageId<T>() where T : IMessage
        {
            return GetMessageId(typeof(T));
        }

        /// <summary>
        /// Get the message ID for a given message type.
        /// </summary>
        public static int? GetMessageId(Type messageType)
        {
            return _messageIds.TryGetValue(messageType, out var id) ? id : null;
        }

        /// <summary>
        /// Get the message type by name.
        /// </summary>
        public static Type? GetMessageTypeByName(string messageName)
        {
            return _messageNames.TryGetValue(messageName, out var type) ? type : null;
        }

        /// <summary>
        /// Create an instance of a message from its ID.
        /// </summary>
        public static IMessage? CreateMessage(int messageId)
        {
            var type = GetMessageType(messageId);
            if (type == null)
                return null;

            return (IMessage?)Activator.CreateInstance(type);
        }

        /// <summary>
        /// Get all registered message types.
        /// </summary>
        public static IEnumerable<Type> GetAllMessageTypes()
        {
            return _messageTypes.Values.Distinct();
        }

        /// <summary>
        /// Check if a message ID is registered.
        /// </summary>
        public static bool IsRegistered(int messageId)
        {
            return _messageTypes.ContainsKey(messageId);
        }
    }
}

