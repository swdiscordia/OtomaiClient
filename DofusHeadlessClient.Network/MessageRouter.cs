using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using DofusHeadlessClient.Protocol;
using Google.Protobuf;

namespace DofusHeadlessClient.Network
{
    /// <summary>
    /// Routes incoming messages to appropriate handlers based on message type.
    /// </summary>
    public class MessageRouter
    {
        private readonly Dictionary<Type, List<Func<IMessage, Task>>> _handlers = new();
        private readonly Dictionary<int, Type> _messageTypeCache = new();

        /// <summary>
        /// Register a handler for a specific message type.
        /// </summary>
        public void RegisterHandler<T>(Func<T, Task> handler) where T : IMessage
        {
            var type = typeof(T);
            if (!_handlers.ContainsKey(type))
            {
                _handlers[type] = new List<Func<IMessage, Task>>();
            }

            _handlers[type].Add(msg => handler((T)msg));
        }

        /// <summary>
        /// Register a handler for a message by ID.
        /// </summary>
        public void RegisterHandler(int messageId, Func<IMessage, Task> handler)
        {
            var messageType = MessageRegistry.GetMessageType(messageId);
            if (messageType == null)
            {
                throw new ArgumentException($"Unknown message ID: {messageId}", nameof(messageId));
            }

            if (!_handlers.ContainsKey(messageType))
            {
                _handlers[messageType] = new List<Func<IMessage, Task>>();
            }

            _handlers[messageType].Add(handler);
        }

        /// <summary>
        /// Route a message to its handlers.
        /// </summary>
        public async Task RouteAsync(IMessage message)
        {
            var type = message.GetType();
            if (_handlers.TryGetValue(type, out var handlers))
            {
                foreach (var handler in handlers)
                {
                    await handler(message);
                }
            }
            else
            {
                Console.WriteLine($"No handler registered for message type: {type.Name}");
            }
        }

        /// <summary>
        /// Route a message from its ID and data.
        /// </summary>
        public async Task RouteAsync(int messageId, byte[] data)
        {
            var messageType = MessageRegistry.GetMessageType(messageId);
            if (messageType == null)
            {
                Console.WriteLine($"Unknown message ID: {messageId}");
                return;
            }

            var message = MessageRegistry.CreateMessage(messageId);
            if (message == null)
            {
                Console.WriteLine($"Failed to create message instance for ID: {messageId}");
                return;
            }

            message.MergeFrom(data);
            await RouteAsync(message);
        }
    }
}

