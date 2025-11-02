namespace DofusHeadlessClient.Protocol
{
    /// <summary>
    /// Base interface for all Dofus protocol messages.
    /// All messages must implement Google.Protobuf.IMessage
    /// </summary>
    public interface IDofusMessage : Google.Protobuf.IMessage
    {
        /// <summary>
        /// Unique identifier for the message type.
        /// Used for message routing and deserialization.
        /// </summary>
        int MessageId { get; }
    }
}

