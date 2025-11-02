using System;
using System.Threading.Tasks;
using DofusHeadlessClient.Authentication;
using DofusHeadlessClient.Game;
using Serilog;

namespace DofusHeadlessClient
{
    class Program
    {
        static async Task Main(string[] args)
        {
            // Initialize logging
            Log.Logger = new LoggerConfiguration()
                .WriteTo.Console()
                .CreateLogger();

            Log.Information("Dofus Headless Client Starting...");

            // Example usage
            var client = new DofusClient();
            
            try
            {
                // TODO: Implement full client initialization
                Log.Information("Client initialized successfully");
            }
            catch (Exception ex)
            {
                Log.Error(ex, "Failed to initialize client");
            }
            finally
            {
                await client.DisposeAsync();
                Log.CloseAndFlush();
            }
        }
    }

    /// <summary>
    /// Main Dofus client class.
    /// </summary>
    public class DofusClient : IAsyncDisposable
    {
        private readonly HaapiClient _haapiClient;
        private readonly ZaapClient _zaapClient;
        private readonly CharacterManager _characterManager;
        private readonly WorldManager _worldManager;
        private readonly MovementManager _movementManager;

        public DofusClient()
        {
            _haapiClient = new HaapiClient();
            _zaapClient = new ZaapClient();
            _characterManager = new CharacterManager();
            _worldManager = new WorldManager();
            _movementManager = new MovementManager(_worldManager);
        }

        /// <summary>
        /// Authenticate and connect to game server.
        /// </summary>
        public async Task<bool> ConnectAsync(string username, string password)
        {
            try
            {
                // Phase 1: Haapi authentication
                var authResult = await _haapiClient.AuthenticateAsync(username, password);
                if (authResult == null)
                {
                    Log.Error("Haapi authentication failed");
                    return false;
                }

                Log.Information("Haapi authentication successful");

                // Phase 2: Zaap connection (TODO: Get Zaap endpoint)
                // var zaapResult = await _zaapClient.AuthenticateAsync(authResult.Token);

                // Phase 3: Game server connection (TODO: Implement)

                return true;
            }
            catch (Exception ex)
            {
                Log.Error(ex, "Connection failed");
                return false;
            }
        }

        public async ValueTask DisposeAsync()
        {
            _haapiClient?.Dispose();
            _zaapClient?.Dispose();
            await Task.CompletedTask;
        }
    }
}

