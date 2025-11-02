using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using Newtonsoft.Json;

namespace ProtocolExtractor
{
    /// <summary>
    /// Analyzer using ILSpy command line to decompile protocol DLLs and extract message IDs.
    /// </summary>
    public class ILSpyAnalyzer
    {
        private readonly string? _ilspyCmdPath;
        private readonly string _dllDirectory;
        private readonly string _outputPath;

        public ILSpyAnalyzer(string? ilspyCmdPath, string dllDirectory, string outputPath)
        {
            _ilspyCmdPath = ilspyCmdPath ?? FindILSpyCmd();
            _dllDirectory = dllDirectory;
            _outputPath = outputPath;
            Directory.CreateDirectory(outputPath);
        }

        /// <summary>
        /// Try to find ilspycmd in common locations.
        /// </summary>
        private string? FindILSpyCmd()
        {
            // Common ILSpy installation paths
            var paths = new List<string>
            {
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "ILSpy", "ilspycmd.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), "ILSpy", "ilspycmd.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "ILSpy", "ilspycmd.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".dotnet", "tools", "ilspycmd.exe"),
            };

            // Try to find in PATH
            try
            {
                var pathEnv = Environment.GetEnvironmentVariable("PATH") ?? "";
                var pathDirs = pathEnv.Split(Path.PathSeparator);
                foreach (var dir in pathDirs)
                {
                    var fullPath = Path.Combine(dir, "ilspycmd.exe");
                    if (File.Exists(fullPath))
                    {
                        paths.Add(fullPath);
                    }
                }
            }
            catch
            {
                // Ignore errors when checking PATH
            }

            return paths.FirstOrDefault(File.Exists);
        }

        /// <summary>
        /// Decompile protocol DLLs and analyze for message IDs.
        /// </summary>
        public void AnalyzeProtocolDlls()
        {
            if (string.IsNullOrEmpty(_ilspyCmdPath) || !File.Exists(_ilspyCmdPath))
            {
                Console.WriteLine("ILSpy command line not found. Please install ILSpy or specify path.");
                Console.WriteLine("Expected: ilspycmd.exe");
                return;
            }

            Console.WriteLine($"Using ILSpy: {_ilspyCmdPath}");

            var protocolDlls = new[]
            {
                "Ankama.Dofus.Protocol.Connection.dll",
                "Ankama.Dofus.Protocol.Game.dll"
            };

            var allFindings = new List<MessageIdFinding>();

            foreach (var dllName in protocolDlls)
            {
                var dllPath = Path.Combine(_dllDirectory, dllName);
                if (!File.Exists(dllPath))
                {
                    Console.WriteLine($"DLL not found: {dllPath}");
                    continue;
                }

                Console.WriteLine($"Analyzing {dllName}...");
                var findings = DecompileAndAnalyze(dllPath, dllName);
                allFindings.AddRange(findings);
            }

            // Save results
            var outputFile = Path.Combine(_outputPath, "ilspy-message-ids.json");
            File.WriteAllText(outputFile, JsonConvert.SerializeObject(allFindings, Formatting.Indented));
            Console.WriteLine($"Found {allFindings.Count} message ID references");
            Console.WriteLine($"Saved to: {outputFile}");

            // Generate C# code mappings
            GenerateMessageIdMappings(allFindings);
        }

        /// <summary>
        /// Decompile a DLL and extract message IDs.
        /// </summary>
        private List<MessageIdFinding> DecompileAndAnalyze(string dllPath, string dllName)
        {
            var findings = new List<MessageIdFinding>();
            var decompiledCode = DecompileDll(dllPath);

            if (string.IsNullOrEmpty(decompiledCode))
            {
                Console.WriteLine($"Failed to decompile {dllName}");
                return findings;
            }

            // Save decompiled code for inspection
            var codeFile = Path.Combine(_outputPath, $"{Path.GetFileNameWithoutExtension(dllName)}.cs");
            File.WriteAllText(codeFile, decompiledCode);
            Console.WriteLine($"Decompiled code saved to: {codeFile}");

            // Analyze for message IDs
            var lines = decompiledCode.Split('\n');
            
            // 1. Look for protocolId fields or properties
            findings.AddRange(FindProtocolIdFields(lines, dllName));

            // 2. Look for message ID constants
            findings.AddRange(FindMessageIdConstants(lines, dllName));

            // 3. Look for enums with message IDs
            findings.AddRange(FindMessageIdEnums(lines, dllName));

            // 4. Look for dictionary/mapping structures
            findings.AddRange(FindMessageIdMappings(lines, dllName));

            // 5. Look for switch statements with message IDs
            findings.AddRange(FindMessageIdSwitches(lines, dllName));

            return findings;
        }

        /// <summary>
        /// Decompile DLL using ILSpy command line.
        /// </summary>
        private string DecompileDll(string dllPath)
        {
            var tempOutput = Path.Combine(_outputPath, $"temp_{Guid.NewGuid()}.cs");
            
            try
            {
                var processInfo = new ProcessStartInfo
                {
                    FileName = _ilspyCmdPath,
                    Arguments = $"\"{dllPath}\" -o \"{tempOutput}\"",
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    UseShellExecute = false,
                    CreateNoWindow = true
                };

                using var process = Process.Start(processInfo);
                if (process == null)
                {
                    Console.WriteLine($"Failed to start ILSpy process for {Path.GetFileName(dllPath)}");
                    return string.Empty;
                }

                // Read output/error asynchronously
                var outputBuilder = new System.Text.StringBuilder();
                var errorBuilder = new System.Text.StringBuilder();
                
                process.OutputDataReceived += (sender, e) => {
                    if (!string.IsNullOrEmpty(e.Data))
                        outputBuilder.AppendLine(e.Data);
                };
                process.ErrorDataReceived += (sender, e) => {
                    if (!string.IsNullOrEmpty(e.Data))
                        errorBuilder.AppendLine(e.Data);
                };
                
                process.BeginOutputReadLine();
                process.BeginErrorReadLine();
                
                if (!process.WaitForExit(60000)) // 60 second timeout
                {
                    process.Kill();
                    Console.WriteLine($"ILSpy timeout for {Path.GetFileName(dllPath)}");
                    if (File.Exists(tempOutput))
                        File.Delete(tempOutput);
                    return string.Empty;
                }
                
                var error = errorBuilder.ToString();
                var output = outputBuilder.ToString();
                
                if (process.ExitCode != 0)
                {
                    Console.WriteLine($"ILSpy exited with code {process.ExitCode} for {Path.GetFileName(dllPath)}");
                    if (!string.IsNullOrEmpty(error))
                    {
                        var errorPreview = error.Length > 500 ? error.Substring(0, 500) + "..." : error;
                        Console.WriteLine($"ILSpy error: {errorPreview}");
                    }
                    if (!string.IsNullOrEmpty(output))
                    {
                        var outputPreview = output.Length > 200 ? output.Substring(0, 200) + "..." : output;
                        Console.WriteLine($"ILSpy output: {outputPreview}");
                    }
                    if (File.Exists(tempOutput))
                        File.Delete(tempOutput);
                    return string.Empty;
                }

                if (File.Exists(tempOutput))
                {
                    var code = File.ReadAllText(tempOutput);
                    File.Delete(tempOutput);
                    return code;
                }
                
                if (!string.IsNullOrEmpty(error))
                {
                    Console.WriteLine($"ILSpy warning for {Path.GetFileName(dllPath)}: {error.Substring(0, Math.Min(200, error.Length))}");
                }

                return string.Empty;
            }
            catch (Exception ex)
            {
                Console.WriteLine($"Error decompiling {dllPath}: {ex.Message}");
                if (File.Exists(tempOutput))
                    File.Delete(tempOutput);
                return string.Empty;
            }
        }

        private List<MessageIdFinding> FindProtocolIdFields(string[] lines, string source)
        {
            var findings = new List<MessageIdFinding>();
            var pattern = new Regex(@"(?:public|private|protected|internal)\s+(?:readonly\s+)?(?:long|int|uint|short|ushort)\s+protocolId", RegexOptions.IgnoreCase);

            for (int i = 0; i < lines.Length; i++)
            {
                if (pattern.IsMatch(lines[i]))
                {
                    var className = ExtractClassName(lines, i);
                    findings.Add(new MessageIdFinding
                    {
                        Type = FindingType.ProtocolIdField,
                        LineNumber = i + 1,
                        Value = null,
                        Context = $"{source}::{className}",
                        Code = lines[i].Trim(),
                        Source = source
                    });
                }
            }

            return findings;
        }

        private List<MessageIdFinding> FindMessageIdConstants(string[] lines, string source)
        {
            var findings = new List<MessageIdFinding>();
            var pattern = new Regex(@"(?:public|private|protected|internal|static)\s+const\s+(?:int|uint|short|ushort)\s+(\w+)\s*=\s*(\d+)", RegexOptions.IgnoreCase);

            for (int i = 0; i < lines.Length; i++)
            {
                var matches = pattern.Matches(lines[i]);
                foreach (Match match in matches)
                {
                    var name = match.Groups[1].Value;
                    // Try to parse as long first, then check if it fits in int
                    if (long.TryParse(match.Groups[2].Value, out var longValue))
                    {
                        // Filter potential message IDs (typically 0-65535)
                        if (longValue >= 0 && longValue < 65536 && longValue <= int.MaxValue && IsLikelyMessageId(name))
                        {
                            int value = (int)longValue;
                            findings.Add(new MessageIdFinding
                            {
                                Type = FindingType.Constant,
                                LineNumber = i + 1,
                                Value = value,
                                Context = name,
                                Code = lines[i].Trim(),
                                Source = source
                            });
                        }
                    }
                }
            }

            return findings;
        }

        private List<MessageIdFinding> FindMessageIdEnums(string[] lines, string source)
        {
            var findings = new List<MessageIdFinding>();
            var enumPattern = new Regex(@"(?:public|internal)\s+enum\s+(\w+)", RegexOptions.IgnoreCase);
            var valuePattern = new Regex(@"(\w+)\s*=\s*(\d+)", RegexOptions.IgnoreCase);

            string? currentEnum = null;
            int braceCount = 0;
            bool inEnum = false;

            for (int i = 0; i < lines.Length; i++)
            {
                var enumMatch = enumPattern.Match(lines[i]);
                if (enumMatch.Success && IsMessageIdEnum(enumMatch.Groups[1].Value))
                {
                    currentEnum = enumMatch.Groups[1].Value;
                    inEnum = true;
                    braceCount = 0;
                }

                if (inEnum)
                {
                    braceCount += lines[i].Count(c => c == '{');
                    braceCount -= lines[i].Count(c => c == '}');

                    var valueMatch = valuePattern.Match(lines[i]);
                    if (valueMatch.Success)
                    {
                        // Try to parse as long first, then check if it fits in int
                        if (long.TryParse(valueMatch.Groups[2].Value, out var longValue) && 
                            longValue >= 0 && longValue <= int.MaxValue)
                        {
                            int value = (int)longValue;
                            findings.Add(new MessageIdFinding
                            {
                                Type = FindingType.EnumValue,
                                LineNumber = i + 1,
                                Value = value,
                                Context = $"{currentEnum}.{valueMatch.Groups[1].Value}",
                                Code = lines[i].Trim(),
                                Source = source
                            });
                        }
                    }

                    if (braceCount <= 0)
                    {
                        inEnum = false;
                        currentEnum = null;
                    }
                }
            }

            return findings;
        }

        private List<MessageIdFinding> FindMessageIdMappings(string[] lines, string source)
        {
            var findings = new List<MessageIdFinding>();
            var pattern = new Regex(@"Dictionary<.*?(?:int|uint).*?,\s*.*?(?:Type|string|Message)|\w+\s*\[\s*\]\s*=.*?Message", RegexOptions.IgnoreCase);

            for (int i = 0; i < lines.Length; i++)
            {
                if (pattern.IsMatch(lines[i]) && (lines[i].Contains("Message", StringComparison.OrdinalIgnoreCase) || 
                                                   lines[i].Contains("Protocol", StringComparison.OrdinalIgnoreCase)))
                {
                    findings.Add(new MessageIdFinding
                    {
                        Type = FindingType.Mapping,
                        LineNumber = i + 1,
                        Value = null,
                        Context = "Dictionary/Array mapping",
                        Code = lines[i].Trim(),
                        Source = source
                    });
                }
            }

            return findings;
        }

        private List<MessageIdFinding> FindMessageIdSwitches(string[] lines, string source)
        {
            var findings = new List<MessageIdFinding>();
            var switchPattern = new Regex(@"switch\s*\(\s*(\w+)\s*\)", RegexOptions.IgnoreCase);
            var casePattern = new Regex(@"case\s+(\d+)\s*:", RegexOptions.IgnoreCase);

            bool inSwitch = false;
            string? switchVariable = null;

            for (int i = 0; i < lines.Length; i++)
            {
                var switchMatch = switchPattern.Match(lines[i]);
                if (switchMatch.Success)
                {
                    switchVariable = switchMatch.Groups[1].Value;
                    if (IsMessageIdVariable(switchVariable))
                    {
                        inSwitch = true;
                    }
                }

                if (inSwitch)
                {
                    var caseMatch = casePattern.Match(lines[i]);
                    if (caseMatch.Success)
                    {
                        // Try to parse as long first, then check if it fits in int
                        if (long.TryParse(caseMatch.Groups[1].Value, out var longValue) && 
                            longValue >= 0 && longValue <= int.MaxValue)
                        {
                            int value = (int)longValue;
                            findings.Add(new MessageIdFinding
                            {
                                Type = FindingType.SwitchCase,
                                LineNumber = i + 1,
                                Value = value,
                                Context = $"switch({switchVariable})",
                                Code = lines[i].Trim(),
                                Source = source
                            });
                        }
                    }

                    if (lines[i].Contains("}") && !lines[i].Contains("{"))
                    {
                        inSwitch = false;
                        switchVariable = null;
                    }
                }
            }

            return findings;
        }

        private string? ExtractClassName(string[] lines, int fieldLine)
        {
            for (int i = fieldLine; i >= Math.Max(0, fieldLine - 20); i--)
            {
                var match = Regex.Match(lines[i], @"(?:public|internal)\s+class\s+(\w+)");
                if (match.Success)
                {
                    return match.Groups[1].Value;
                }
            }
            return null;
        }

        private bool IsLikelyMessageId(string name)
        {
            var keywords = new[] { "Message", "Protocol", "Cmd", "Evt", "Id", "Type", "Network" };
            return keywords.Any(k => name.IndexOf(k, StringComparison.OrdinalIgnoreCase) >= 0);
        }

        private bool IsMessageIdEnum(string enumName)
        {
            var keywords = new[] { "Message", "Protocol", "Type", "Id", "Cmd", "Evt", "Network" };
            return keywords.Any(k => enumName.IndexOf(k, StringComparison.OrdinalIgnoreCase) >= 0);
        }

        private bool IsMessageIdVariable(string variableName)
        {
            var patterns = new[] { "id", "messageId", "protocolId", "type", "msgId" };
            return patterns.Any(p => variableName.IndexOf(p, StringComparison.OrdinalIgnoreCase) >= 0);
        }

        private void GenerateMessageIdMappings(List<MessageIdFinding> findings)
        {
            var mappings = new Dictionary<int, List<string>>();

            foreach (var finding in findings.Where(f => f.Value.HasValue))
            {
                var id = finding.Value!.Value;
                if (!mappings.ContainsKey(id))
                {
                    mappings[id] = new List<string>();
                }
                mappings[id].Add(finding.Context ?? finding.Code);
            }

            var mappingsFile = Path.Combine(_outputPath, "message-id-mappings.json");
            var json = JsonConvert.SerializeObject(new { mappings }, Formatting.Indented);
            File.WriteAllText(mappingsFile, json);

            // Generate C# code for MessageRegistry
            GenerateCSharpMappings(mappings);
        }

        private void GenerateCSharpMappings(Dictionary<int, List<string>> mappings)
        {
            var sb = new System.Text.StringBuilder();
            sb.AppendLine("// Auto-generated message ID mappings");
            sb.AppendLine("namespace DofusHeadlessClient.Protocol");
            sb.AppendLine("{");
            sb.AppendLine("    public static partial class MessageIdMappings");
            sb.AppendLine("    {");
            sb.AppendLine("        public static void RegisterAll()");
            sb.AppendLine("        {");

            foreach (var (id, contexts) in mappings.OrderBy(m => m.Key))
            {
                var comment = string.Join(", ", contexts.Distinct().Take(3));
                sb.AppendLine($"            // ID {id}: {comment}");
                sb.AppendLine($"            // MessageRegistry.Register<MessageType>({id}, \"MessageName\");");
            }

            sb.AppendLine("        }");
            sb.AppendLine("    }");
            sb.AppendLine("}");

            var codeFile = Path.Combine(_outputPath, "MessageIdMappings.generated.cs");
            File.WriteAllText(codeFile, sb.ToString());
            Console.WriteLine($"Generated C# mappings: {codeFile}");
        }
    }

    // Extended finding class - extends the one from MessageIdAnalyzer
    // Note: Source property should be added to MessageIdAnalyzer.MessageIdFinding instead
}

