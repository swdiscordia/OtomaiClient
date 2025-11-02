using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using Newtonsoft.Json;

namespace ProtocolExtractor
{
    class Program
    {
        static void Main(string[] args)
        {
            var dumpPath = args.Length > 0 ? args[0] : "../dump.cs";
            var outputPath = args.Length > 1 ? args[1] : "../ProtocolAnalysis";
            var dllDirectory = args.Length > 2 ? args[2] : "../DummyDll";
            var ilspyPath = args.Length > 3 ? args[3] : null; // null = auto-detect

            Console.WriteLine($"Extracting protocol from: {dumpPath}");
            Console.WriteLine($"Output directory: {outputPath}");
            Console.WriteLine($"DLL directory: {dllDirectory}");

            Directory.CreateDirectory(outputPath);

            // Extract from dump.cs
            if (File.Exists(dumpPath))
            {
                var extractor = new ProtocolExtractor(dumpPath, outputPath);
                extractor.Extract();
            }
            else
            {
                Console.WriteLine($"Warning: Dump file not found: {dumpPath}");
            }

            // Analyze DLLs with ILSpy
            if (Directory.Exists(dllDirectory))
            {
                Console.WriteLine("\n=== Analyzing Protocol DLLs with ILSpy ===");
                var ilspyAnalyzer = new ILSpyAnalyzer(ilspyPath, dllDirectory, outputPath);
                ilspyAnalyzer.AnalyzeProtocolDlls();
            }
            else
            {
                Console.WriteLine($"Warning: DLL directory not found: {dllDirectory}");
            }
        }
    }

    public class ProtocolExtractor
    {
        private readonly string _dumpPath;
        private readonly string _outputPath;

        public ProtocolExtractor(string dumpPath, string outputPath)
        {
            _dumpPath = dumpPath;
            _outputPath = outputPath;
        }

        public void Extract()
        {
            Console.WriteLine("Reading dump file...");
            var lines = File.ReadAllLines(_dumpPath);

            Console.WriteLine("Extracting Protocol Buffer messages...");
            var messages = ExtractProtobufMessages(lines);

            Console.WriteLine($"Found {messages.Count} Protocol Buffer messages");

            // Extract message types
            var messageTypes = messages.Select(m => new
            {
                m.TypeName,
                m.Namespace,
                m.FullName,
                m.Properties,
                m.IsCommand = m.TypeName.EndsWith("Cmd"),
                m.IsEvent = m.TypeName.EndsWith("Evt"),
                m.IsData = !m.TypeName.EndsWith("Cmd") && !m.TypeName.EndsWith("Evt")
            }).ToList();

            // Save message registry
            var registryPath = Path.Combine(_outputPath, "message-registry.json");
            File.WriteAllText(registryPath, JsonConvert.SerializeObject(messageTypes, Formatting.Indented));
            Console.WriteLine($"Saved message registry to: {registryPath}");

            // Extract authentication flow
            Console.WriteLine("Analyzing authentication flow...");
            var authFlow = AnalyzeAuthenticationFlow(lines);
            var authFlowPath = Path.Combine(_outputPath, "authentication-flow.md");
            File.WriteAllText(authFlowPath, authFlow);
            Console.WriteLine($"Saved authentication flow to: {authFlowPath}");

            // Generate protocol documentation
            GenerateProtocolDocumentation(messages);

            // Analyze for message IDs
            Console.WriteLine("Analyzing message IDs...");
            var analyzer = new MessageIdAnalyzer(dumpPath, outputPath);
            analyzer.Analyze();
        }

        private List<ProtobufMessage> ExtractProtobufMessages(string[] lines)
        {
            var messages = new List<ProtobufMessage>();
            var currentMessage = (ProtobufMessage?)null;

            for (int i = 0; i < lines.Length; i++)
            {
                var line = lines[i];

                // Match: public sealed class MessageName : IMessage<MessageName>
                var messageMatch = Regex.Match(line, @"public\s+sealed\s+class\s+(\w+)\s*:\s*IMessage<(\w+)>");
                if (messageMatch.Success)
                {
                    if (currentMessage != null)
                    {
                        messages.Add(currentMessage);
                    }

                    currentMessage = new ProtobufMessage
                    {
                        TypeName = messageMatch.Groups[1].Value,
                        FullName = messageMatch.Groups[1].Value,
                        Namespace = ExtractNamespace(lines, i),
                        Properties = new List<MessageProperty>()
                    };
                }

                if (currentMessage != null)
                {
                    // Extract properties: public int FieldName { get; set; }
                    var propMatch = Regex.Match(line, @"public\s+(\w+(?:<.+>)?)\s+(\w+)\s*\{\s*get;\s*set;\s*\}");
                    if (propMatch.Success)
                    {
                        currentMessage.Properties.Add(new MessageProperty
                        {
                            Type = propMatch.Groups[1].Value,
                            Name = propMatch.Groups[2].Value
                        });
                    }

                    // Check for end of class (simple heuristic)
                    if (line.Trim() == "}" && currentMessage.Properties.Count > 0)
                    {
                        messages.Add(currentMessage);
                        currentMessage = null;
                    }
                }
            }

            if (currentMessage != null)
            {
                messages.Add(currentMessage);
            }

            return messages;
        }

        private string ExtractNamespace(string[] lines, int messageLineIndex)
        {
            // Look backwards for namespace declaration
            for (int i = messageLineIndex; i >= Math.Max(0, messageLineIndex - 50); i--)
            {
                var nsMatch = Regex.Match(lines[i], @"//\s*Namespace:\s*(.+)");
                if (nsMatch.Success)
                {
                    return nsMatch.Groups[1].Value.Trim();
                }
            }
            return "Unknown";
        }

        private string AnalyzeAuthenticationFlow(string[] lines)
        {
            var flow = new StringBuilder();
            flow.AppendLine("# Dofus Authentication Flow");
            flow.AppendLine();
            flow.AppendLine("## Overview");
            flow.AppendLine("The authentication flow consists of three main phases:");
            flow.AppendLine();
            flow.AppendLine("1. **Haapi (Ankama Authentication Protocol)** - Initial authentication");
            flow.AppendLine("2. **Zaap** - Server connection and ticket validation");
            flow.AppendLine("3. **Game Server** - Game session establishment");
            flow.AppendLine();

            // Look for Haapi/Zaap references
            var haapiReferences = lines.Where(l => l.Contains("Haapi", StringComparison.OrdinalIgnoreCase))
                .Take(20).ToList();
            var zaapReferences = lines.Where(l => l.Contains("Zaap", StringComparison.OrdinalIgnoreCase))
                .Take(20).ToList();

            flow.AppendLine("## Phase 1: Haapi Authentication");
            flow.AppendLine("### Purpose");
            flow.AppendLine("Obtain authentication ticket from Ankama servers.");
            flow.AppendLine();
            flow.AppendLine("### Key Components");
            flow.AppendLine("- `Com.Ankama.HaapiAnkama.dll` - Ankama authentication");
            flow.AppendLine("- `Com.Ankama.HaapiDofus.dll` - Dofus-specific authentication");
            flow.AppendLine();
            flow.AppendLine("### Process");
            flow.AppendLine("1. Send credentials (username/password)");
            flow.AppendLine("2. Receive authentication ticket");
            flow.AppendLine("3. Validate ticket");

            flow.AppendLine();
            flow.AppendLine("## Phase 2: Zaap Connection");
            flow.AppendLine("### Purpose");
            flow.AppendLine("Connect to game server via Zaap gateway.");
            flow.AppendLine();
            flow.AppendLine("### Key Components");
            flow.AppendLine("- `ZaapClient.dll` - Zaap protocol client");
            flow.AppendLine();
            flow.AppendLine("### Process");
            flow.AppendLine("1. Connect to Zaap server");
            flow.AppendLine("2. Authenticate with Haapi ticket");
            flow.AppendLine("3. Receive game server address and session ticket");

            flow.AppendLine();
            flow.AppendLine("## Phase 3: Game Server Connection");
            flow.AppendLine("### Purpose");
            flow.AppendLine("Establish game session with actual game server.");
            flow.AppendLine();
            flow.AppendLine("### Key Components");
            flow.AppendLine("- `Ankama.Dofus.Protocol.Connection.dll` - Connection protocol");
            flow.AppendLine("- `Ankama.Dofus.Protocol.Game.dll` - Game protocol");
            flow.AppendLine("- TLS/DTLS encryption via BouncyCastle");
            flow.AppendLine();
            flow.AppendLine("### Process");
            flow.AppendLine("1. Establish TLS connection to game server");
            flow.AppendLine("2. Send connection handshake");
            flow.AppendLine("3. Authenticate with Zaap session ticket");
            flow.AppendLine("4. Receive character list");
            flow.AppendLine("5. Select character and enter game");

            flow.AppendLine();
            flow.AppendLine("## Network Protocol");
            flow.AppendLine("### Transport Layer");
            flow.AppendLine("- **DotNetty**: TCP networking framework");
            flow.AppendLine("- **Protocol Buffers**: Message serialization");
            flow.AppendLine("- **TLS/DTLS**: Encrypted connections via BouncyCastle");
            flow.AppendLine();
            flow.AppendLine("### Message Format");
            flow.AppendLine("Messages are serialized using Google Protocol Buffers.");
            flow.AppendLine("Each message implements `IMessage<T>` interface.");
            flow.AppendLine();
            flow.AppendLine("### Message Types");
            flow.AppendLine("- **Commands (Cmd)**: Client -> Server requests");
            flow.AppendLine("- **Events (Evt)**: Server -> Client notifications");
            flow.AppendLine("- **Data**: Shared data structures");

            return flow.ToString();
        }

        private void GenerateProtocolDocumentation(List<ProtobufMessage> messages)
        {
            var docPath = Path.Combine(_outputPath, "protocol-documentation.md");
            var doc = new StringBuilder();

            doc.AppendLine("# Dofus Protocol Documentation");
            doc.AppendLine();
            doc.AppendLine($"Generated from dump analysis. Total messages: {messages.Count}");
            doc.AppendLine();

            // Group by namespace
            var byNamespace = messages.GroupBy(m => m.Namespace).OrderBy(g => g.Key);

            foreach (var group in byNamespace)
            {
                doc.AppendLine($"## Namespace: {group.Key}");
                doc.AppendLine();

                foreach (var msg in group.OrderBy(m => m.TypeName))
                {
                    doc.AppendLine($"### {msg.TypeName}");
                    doc.AppendLine();
                    
                    if (msg.Properties.Any())
                    {
                        doc.AppendLine("**Properties:**");
                        doc.AppendLine();
                        foreach (var prop in msg.Properties)
                        {
                            doc.AppendLine($"- `{prop.Type} {prop.Name}`");
                        }
                        doc.AppendLine();
                    }
                }
            }

            File.WriteAllText(docPath, doc.ToString());
            Console.WriteLine($"Saved protocol documentation to: {docPath}");
        }
    }

    public class ProtobufMessage
    {
        public string TypeName { get; set; } = string.Empty;
        public string FullName { get; set; } = string.Empty;
        public string Namespace { get; set; } = string.Empty;
        public List<MessageProperty> Properties { get; set; } = new();
        public bool IsCommand => TypeName.EndsWith("Cmd");
        public bool IsEvent => TypeName.EndsWith("Evt");
    }

    public class MessageProperty
    {
        public string Type { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
    }
}

