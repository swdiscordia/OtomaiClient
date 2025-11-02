using System;
using System.Net;
using System.Threading.Tasks;
using DotNetty.Transport.Bootstrapping;
using DotNetty.Transport.Channels;
using DotNetty.Transport.Channels.Sockets;

namespace DofusHeadlessClient.Network
{
    /// <summary>
    /// Manages network connections to Dofus servers.
    /// Handles both authentication server and game server connections.
    /// </summary>
    public class ConnectionManager : IDisposable
    {
        private readonly Bootstrap _bootstrap;
        private IChannel? _channel;
        private readonly bool _useTls;
        private readonly string? _tlsTargetHost;
        private bool _disposed;

        public ConnectionManager(bool useTls = true, string? tlsTargetHost = null)
        {
            _useTls = useTls;
            _tlsTargetHost = tlsTargetHost;
            var eventLoopGroup = new MultithreadEventLoopGroup();
            _bootstrap = new Bootstrap()
                .Group(eventLoopGroup)
                .Channel<TcpSocketChannel>()
                .Handler(new NetworkChannelInitializer(useTls, tlsTargetHost))
                .Option(ChannelOption.TcpNodelay, true)
                .Option(ChannelOption.SoKeepalive, true);
        }

        /// <summary>
        /// Connect to a server at the specified endpoint.
        /// </summary>
        public async Task<bool> ConnectAsync(IPEndPoint endpoint)
        {
            if (_channel != null && _channel.Active)
            {
                throw new InvalidOperationException("Already connected to a server.");
            }

            try
            {
                _channel = await _bootstrap.ConnectAsync(endpoint);
                return _channel.Active;
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Failed to connect to {endpoint}: {ex.Message}");
                return false;
            }
        }

        /// <summary>
        /// Disconnect from the current server.
        /// </summary>
        public async Task DisconnectAsync()
        {
            if (_channel != null)
            {
                await _channel.CloseAsync();
                _channel = null;
            }
        }

        /// <summary>
        /// Check if currently connected.
        /// </summary>
        public bool IsConnected => _channel?.Active ?? false;

        /// <summary>
        /// Get the current channel.
        /// </summary>
        public IChannel? Channel => _channel;

        public void Dispose()
        {
            if (_disposed)
                return;

            DisconnectAsync().Wait(TimeSpan.FromSeconds(5));
            _disposed = true;
        }
    }
}

