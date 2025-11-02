using System;
using System.Collections.Generic;
using System.Linq;

namespace DofusHeadlessClient.Game
{
    /// <summary>
    /// Manages chat channels and messages.
    /// </summary>
    public class ChatManager
    {
        private readonly Dictionary<string, ChatChannel> _channels = new();
        private readonly List<ChatMessage> _messageHistory = new();

        /// <summary>
        /// Send a message to a channel.
        /// </summary>
        public void SendMessage(string channelName, string message)
        {
            var chatMessage = new ChatMessage
            {
                Channel = channelName,
                Content = message,
                Timestamp = DateTime.UtcNow,
                SenderId = 0, // To be set by the client
                SenderName = "Player" // To be set by the client
            };

            _messageHistory.Add(chatMessage);
            OnMessageSent?.Invoke(chatMessage);
        }

        /// <summary>
        /// Receive a message from the server.
        /// </summary>
        public void ReceiveMessage(ChatMessage message)
        {
            _messageHistory.Add(message);

            if (!_channels.TryGetValue(message.Channel, out var channel))
            {
                channel = new ChatChannel { Name = message.Channel };
                _channels[message.Channel] = channel;
            }

            channel.Messages.Add(message);
            OnMessageReceived?.Invoke(message);
        }

        /// <summary>
        /// Get channel by name.
        /// </summary>
        public ChatChannel? GetChannel(string channelName)
        {
            return _channels.TryGetValue(channelName, out var channel) ? channel : null;
        }

        /// <summary>
        /// Get all channels.
        /// </summary>
        public IEnumerable<ChatChannel> GetAllChannels()
        {
            return _channels.Values;
        }

        /// <summary>
        /// Get recent message history.
        /// </summary>
        public IEnumerable<ChatMessage> GetRecentMessages(int count = 50)
        {
            return _messageHistory.TakeLast(count);
        }

        /// <summary>
        /// Event fired when a message is sent.
        /// </summary>
        public event Action<ChatMessage>? OnMessageSent;

        /// <summary>
        /// Event fired when a message is received.
        /// </summary>
        public event Action<ChatMessage>? OnMessageReceived;
    }

    /// <summary>
    /// Chat channel.
    /// </summary>
    public class ChatChannel
    {
        public string Name { get; set; } = string.Empty;
        public ChannelType Type { get; set; }
        public List<ChatMessage> Messages { get; set; } = new();
    }

    /// <summary>
    /// Channel type.
    /// </summary>
    public enum ChannelType
    {
        General,
        Trade,
        Recruitment,
        Alignment,
        Guild,
        Private,
        System
    }

    /// <summary>
    /// Chat message.
    /// </summary>
    public class ChatMessage
    {
        public string Channel { get; set; } = string.Empty;
        public string Content { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public long SenderId { get; set; }
        public string SenderName { get; set; } = string.Empty;
    }
}

