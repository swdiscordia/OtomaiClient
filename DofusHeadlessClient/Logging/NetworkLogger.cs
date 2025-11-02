using System;
using System.Text;
using Serilog;

namespace DofusHeadlessClient.Logging
{
    /// <summary>
    /// Logger for network-related events.
    /// Provides hexdump functionality for debugging network traffic.
    /// </summary>
    public static class NetworkLogger
    {
        private static readonly ILogger _logger = Log.ForContext("SourceContext", "Network");

        /// <summary>
        /// Log incoming message.
        /// </summary>
        public static void LogIncoming(int messageId, byte[] data)
        {
            _logger.Information("Incoming message: ID={MessageId}, Length={Length}", messageId, data.Length);
        }

        /// <summary>
        /// Log outgoing message.
        /// </summary>
        public static void LogOutgoing(int messageId, byte[] data)
        {
            _logger.Information("Outgoing message: ID={MessageId}, Length={Length}", messageId, data.Length);
        }

        /// <summary>
        /// Log connection event.
        /// </summary>
        public static void LogConnection(string endpoint, bool connected)
        {
            var status = connected ? "connected" : "disconnected";
            _logger.Information("Connection {Status} to {Endpoint}", status, endpoint);
        }

        /// <summary>
        /// Log error.
        /// </summary>
        public static void LogError(Exception exception, string context)
        {
            _logger.Error(exception, "Network error in {Context}", context);
        }

        /// <summary>
        /// Create hexdump of data for debugging.
        /// </summary>
        public static string HexDump(byte[] data, int bytesPerLine = 16)
        {
            var sb = new StringBuilder();
            var offset = 0;

            while (offset < data.Length)
            {
                // Offset
                sb.Append($"{offset:X8}  ");

                // Hex bytes
                for (int i = 0; i < bytesPerLine; i++)
                {
                    if (offset + i < data.Length)
                    {
                        sb.Append($"{data[offset + i]:X2} ");
                    }
                    else
                    {
                        sb.Append("   ");
                    }

                    if (i == 7)
                        sb.Append(" ");
                }

                sb.Append(" |");

                // ASCII representation
                for (int i = 0; i < bytesPerLine && offset + i < data.Length; i++)
                {
                    var b = data[offset + i];
                    sb.Append(b >= 32 && b < 127 ? (char)b : '.');
                }

                sb.AppendLine("|");
                offset += bytesPerLine;
            }

            return sb.ToString();
        }

        /// <summary>
        /// Log hexdump of data.
        /// </summary>
        public static void LogHexDump(byte[] data, string label = "Data")
        {
            var dump = HexDump(data);
            _logger.Debug("{Label}:\n{Dump}", label, dump);
        }
    }
}

