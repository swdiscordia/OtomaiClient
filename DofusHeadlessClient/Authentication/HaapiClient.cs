
using System;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;
using Newtonsoft.Json;

namespace DofusHeadlessClient.Authentication
{
    /// <summary>
    /// Client for Haapi (Ankama Authentication Protocol) service.
    /// Handles initial authentication and token management.
    /// </summary>
    public class HaapiClient : IDisposable
    {
        private readonly HttpClient _httpClient;
        private readonly string _baseUrl;
        private bool _disposed;

        public HaapiClient(string? baseUrl = null)
        {
            _baseUrl = baseUrl ?? "https://haapi.ankama.com";
            _httpClient = new HttpClient
            {
                BaseAddress = new Uri(_baseUrl),
                Timeout = TimeSpan.FromSeconds(30)
            };
        }

        /// <summary>
        /// Authenticate with username and password.
        /// </summary>
        public async Task<HaapiAuthResult?> AuthenticateAsync(string username, string password)
        {
            var request = new
            {
                login = username,
                password = password
            };

            var json = JsonConvert.SerializeObject(request);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            try
            {
                var response = await _httpClient.PostAsync("/login", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    return JsonConvert.DeserializeObject<HaapiAuthResult>(responseContent);
                }
                else
                {
                    Console.WriteLine($"Haapi authentication failed: {response.StatusCode}");
                    return null;
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Haapi authentication error: {ex.Message}");
                return null;
            }
        }

        /// <summary>
        /// Validate an authentication token.
        /// </summary>
        public async Task<bool> ValidateTokenAsync(string token)
        {
            _httpClient.DefaultRequestHeaders.Clear();
            _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {token}");

            try
            {
                var response = await _httpClient.GetAsync("/token/validate");
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Token validation error: {ex.Message}");
                return false;
            }
        }

        /// <summary>
        /// Refresh an authentication token.
        /// </summary>
        public async Task<HaapiAuthResult?> RefreshTokenAsync(string refreshToken)
        {
            var request = new { refresh_token = refreshToken };
            var json = JsonConvert.SerializeObject(request);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            try
            {
                var response = await _httpClient.PostAsync("/token/refresh", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    return JsonConvert.DeserializeObject<HaapiAuthResult>(responseContent);
                }

                return null;
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Token refresh error: {ex.Message}");
                return null;
            }
        }

        public void Dispose()
        {
            if (_disposed)
                return;

            _httpClient?.Dispose();
            _disposed = true;
        }
    }

    /// <summary>
    /// Result of Haapi authentication.
    /// </summary>
    public class HaapiAuthResult
    {
        [JsonProperty("token")]
        public string Token { get; set; } = string.Empty;

        [JsonProperty("refresh_token")]
        public string? RefreshToken { get; set; }

        [JsonProperty("expires_in")]
        public int ExpiresIn { get; set; }

        [JsonProperty("account_id")]
        public long AccountId { get; set; }
    }
}

