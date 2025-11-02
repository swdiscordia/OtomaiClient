using DotNetty.Transport.Channels;

namespace DofusHeadlessClient.Network
{
    /// <summary>
    /// Initializes the channel pipeline with necessary handlers.
    /// </summary>
    public class NetworkChannelInitializer : ChannelInitializer<ISocketChannel>
    {
        private readonly bool _useTls;
        private readonly string? _tlsTargetHost;

        public NetworkChannelInitializer(bool useTls = true, string? tlsTargetHost = null)
        {
            _useTls = useTls;
            _tlsTargetHost = tlsTargetHost;
        }

        protected override void InitChannel(ISocketChannel channel)
        {
            var pipeline = channel.Pipeline();

            // Add TLS handler if required
            // TODO: Uncomment when TLS handler is fully implemented
            // if (_useTls && !string.IsNullOrEmpty(_tlsTargetHost))
            // {
            //     var tlsHandler = TlsHandlerFactory.CreateClientHandler(_tlsTargetHost);
            //     pipeline.AddLast("tls", tlsHandler);
            // }

            // Add message codec
            pipeline.AddLast("codec", new MessageCodec());

            // Add message router/handler (to be implemented)
            // pipeline.AddLast("handler", new GameMessageHandler());
        }
    }
}

