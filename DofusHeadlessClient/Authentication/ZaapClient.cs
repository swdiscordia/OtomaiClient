using System;
using System.Net;
using System.Threading.Tasks;
using DofusHeadlessClient.Network;

namespace DofusHeadlessClient.Authentication
{
    /// <summary>
    /// Client for Zaap gateway service.
    /// Zaap acts as an intermediary between the client and game servers.
    /// </summary>
    public class ZaapClient : IDisposable
    {
        private readonly ConnectionManager _connectionManager;
        private bool _disposed;

        public ZaapClient()
        {
            _connectionManager = new ConnectionManager();
        }

        /// <summary>
        /// Connect to Zaap server.
        /// </summary>
        public async Task<bool> ConnectAsync(IPEndPoint endpoint)
        {
            return await _connectionManager.ConnectAsync(endpoint);
        }

        /// <summary>
        /// Authenticate with Haapi token and get game server information.
        /// </summary>
        public async Task<ZaapAuthResult?> AuthenticateAsync(string haapiToken)
        {
            // TODO: Implement Zaap protocol messages
            // 1. Send authentication frame with Haapi token
            // 2. Receive game server address and session ticket
            // 3. Return result with server info

            await Task.Delay(100); // Placeholder
            return null;
        }

        /// <summary>
        /// Disconnect from Zaap server.
        /// </summary>
        public async Task DisconnectAsync()
        {
            await _connectionManager.DisconnectAsync();
        }

        public bool IsConnected => _connectionManager.IsConnected;

        public void Dispose()
        {
            if (_disposed)
                return;

            _connectionManager?.Dispose();
            _disposed = true;
        }
    }

    /// <summary>
    /// Result of Zaap authentication containing game server information.
    /// </summary>
    public class ZaapAuthResult
    {
        /// <summary>
        /// Game server endpoint to connect to.
        /// </summary>
        public IPEndPoint GameServerEndpoint { get; set; } = null!;

        /// <summary>
        /// Session ticket for game server authentication.
        /// </summary>
        public string SessionTicket { get; set; } = string.Empty;

        /// <summary>
        /// List of available characters.
        /// </summary>
        public CharacterInfo[] Characters { get; set; } = Array.Empty<CharacterInfo>();
    }

    /// <summary>
    /// Character information from Zaap.
    /// </summary>
    public class CharacterInfo
    {
        public long Id { get; set; }
        public string Name { get; set; } = string.Empty;
        public int Level { get; set; }
        public string Breed { get; set; } = string.Empty;
    }
}

