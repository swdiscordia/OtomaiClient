using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using Newtonsoft.Json;

namespace ProtocolExtractor
{
    /// <summary>
    /// Analyzer to extract message IDs from dump.cs and other sources.
    /// </summary>
    public class MessageIdAnalyzer
    {
        private readonly string _dumpPath;
        private readonly string _outputPath;

        public MessageIdAnalyzer(string dumpPath, string outputPath)
        {
            _dumpPath = dumpPath;
            _outputPath = outputPath;
        }

        /// <summary>
        /// Analyze dump.cs for message ID patterns.
        /// </summary>
        public void Analyze()
        {
            Console.WriteLine("Analyzing dump.cs for message IDs...");
            var lines = File.ReadAllLines(_dumpPath);

            var findings = new List<MessageIdFinding>();

            // 1. Look for protocolId fields
            findings.AddRange(FindProtocolIdFields(lines));

            // 2. Look for constants that might be message IDs
            findings.AddRange(FindMessageIdConstants(lines));

            // 3. Look for enum definitions that might contain message IDs
            findings.AddRange(FindMessageIdEnums(lines));

            // 4. Look for dictionary/lookup mappings
            findings.AddRange(FindMessageIdMappings(lines));

            // Save results
            var outputFile = Path.Combine(_outputPath, "message-id-findings.json");
            File.WriteAllText(outputFile, JsonConvert.SerializeObject(findings, Formatting.Indented));
            Console.WriteLine($"Found {findings.Count} potential message ID references");
            Console.WriteLine($"Saved to: {outputFile}");

            // Generate report
            GenerateReport(findings);
        }

        private List<MessageIdFinding> FindProtocolIdFields(string[] lines)
        {
            var findings = new List<MessageIdFinding>();
            var pattern = new Regex(@"public\s+(?:long|int|uint|short|ushort)\s+protocolId", RegexOptions.IgnoreCase);

            for (int i = 0; i < lines.Length; i++)
            {
                var match = pattern.Match(lines[i]);
                if (match.Success)
                {
                    // Try to find the class name
                    var className = ExtractClassName(lines, i);
                    findings.Add(new MessageIdFinding
                    {
                        Type = FindingType.ProtocolIdField,
                        LineNumber = i + 1,
                        Value = null,
                        Context = className,
                        Code = lines[i].Trim()
                    });
                }
            }

            return findings;
        }

        private List<MessageIdFinding> FindMessageIdConstants(string[] lines)
        {
            var findings = new List<MessageIdFinding>();
            // Look for constants that might be message IDs (typically 3-5 digit numbers)
            var pattern = new Regex(@"const\s+(?:int|uint|short|ushort)\s+(\w+)\s*=\s*(\d{3,})", RegexOptions.IgnoreCase);

            for (int i = 0; i < lines.Length; i++)
            {
                var matches = pattern.Matches(lines[i]);
                foreach (Match match in matches)
                {
                    var name = match.Groups[1].Value;
                    
                    // Try to parse as long first, then check if it fits in int
                    if (long.TryParse(match.Groups[2].Value, out var longValue))
                    {
                        // Filter out values that are too large for message IDs (typically 0-65535)
                        if (longValue > 0 && longValue <= 65535)
                        {
                            int value = (int)longValue;
                            
                            // Filter out unlikely message IDs (common constants)
                            if (!IsCommonConstant(name))
                            {
                                findings.Add(new MessageIdFinding
                                {
                                    Type = FindingType.Constant,
                                    LineNumber = i + 1,
                                    Value = value,
                                    Context = name,
                                    Code = lines[i].Trim()
                                });
                            }
                        }
                    }
                }
            }

            return findings;
        }

        private List<MessageIdFinding> FindMessageIdEnums(string[] lines)
        {
            var findings = new List<MessageIdFinding>();
            var enumPattern = new Regex(@"enum\s+(\w+)\s*\{", RegexOptions.IgnoreCase);
            var enumValuePattern = new Regex(@"(\w+)\s*=\s*(\d+)", RegexOptions.IgnoreCase);

            string? currentEnum = null;
            int enumStart = -1;

            for (int i = 0; i < lines.Length; i++)
            {
                var enumMatch = enumPattern.Match(lines[i]);
                if (enumMatch.Success)
                {
                    currentEnum = enumMatch.Groups[1].Value;
                    enumStart = i;
                }

                if (currentEnum != null && (lines[i].Contains("}") || enumPattern.Match(lines[i]).Success))
                {
                    if (i > enumStart + 1)
                    {
                        // Check if this enum might be message IDs
                        if (IsMessageIdEnum(currentEnum))
                        {
                            for (int j = enumStart; j < i; j++)
                            {
                                var valueMatch = enumValuePattern.Match(lines[j]);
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
                                            LineNumber = j + 1,
                                            Value = value,
                                            Context = $"{currentEnum}.{valueMatch.Groups[1].Value}",
                                            Code = lines[j].Trim()
                                        });
                                    }
                                }
                            }
                        }
                    }
                    currentEnum = null;
                }
            }

            return findings;
        }

        private List<MessageIdFinding> FindMessageIdMappings(string[] lines)
        {
            var findings = new List<MessageIdFinding>();
            // Look for Dictionary<int, Type> or similar mappings
            var pattern = new Regex(@"Dictionary<.*int.*,.*>|Dictionary<.*Type.*,.*int.*>", RegexOptions.IgnoreCase);

            for (int i = 0; i < lines.Length; i++)
            {
                var match = pattern.Match(lines[i]);
                if (match.Success && (lines[i].Contains("Message") || lines[i].Contains("Protocol")))
                {
                    findings.Add(new MessageIdFinding
                    {
                        Type = FindingType.Mapping,
                        LineNumber = i + 1,
                        Value = null,
                        Context = "Dictionary mapping",
                        Code = lines[i].Trim()
                    });
                }
            }

            return findings;
        }

        private string? ExtractClassName(string[] lines, int fieldLine)
        {
            // Look backwards for class declaration
            for (int i = fieldLine; i >= Math.Max(0, fieldLine - 20); i--)
            {
                var match = Regex.Match(lines[i], @"public\s+class\s+(\w+)");
                if (match.Success)
                {
                    return match.Groups[1].Value;
                }
            }
            return null;
        }

        private bool IsCommonConstant(string name)
        {
            var common = new[] { "Max", "Min", "Default", "Size", "Limit", "Timeout", "Delay", "Port" };
            return common.Any(c => name.Contains(c));
        }

        private bool IsMessageIdEnum(string enumName)
        {
            var keywords = new[] { "Message", "Protocol", "Type", "Id", "Cmd", "Evt" };
            return keywords.Any(k => enumName.IndexOf(k, StringComparison.OrdinalIgnoreCase) >= 0);
        }

        private void GenerateReport(List<MessageIdFinding> findings)
        {
            var reportPath = Path.Combine(_outputPath, "message-id-analysis-report.md");
            var sb = new System.Text.StringBuilder();

            sb.AppendLine("# Message ID Analysis Report");
            sb.AppendLine();
            sb.AppendLine($"Generated: {DateTime.Now}");
            sb.AppendLine($"Total findings: {findings.Count}");
            sb.AppendLine();

            // Group by type
            var byType = findings.GroupBy(f => f.Type).OrderBy(g => g.Key.ToString());

            foreach (var group in byType)
            {
                sb.AppendLine($"## {group.Key}");
                sb.AppendLine();

                foreach (var finding in group.OrderBy(f => f.LineNumber))
                {
                    sb.AppendLine($"**Line {finding.LineNumber}**: `{finding.Code}`");
                    if (finding.Value.HasValue)
                    {
                        sb.AppendLine($"- Value: {finding.Value}");
                    }
                    sb.AppendLine($"- Context: {finding.Context}");
                    sb.AppendLine();
                }
            }

            File.WriteAllText(reportPath, sb.ToString());
            Console.WriteLine($"Report saved to: {reportPath}");
        }
    }

    public class MessageIdFinding
    {
        public FindingType Type { get; set; }
        public int LineNumber { get; set; }
        public int? Value { get; set; }
        public string? Context { get; set; }
        public string Code { get; set; } = string.Empty;
        public string? Source { get; set; }
    }

    public enum FindingType
    {
        ProtocolIdField,
        Constant,
        EnumValue,
        Mapping,
        SwitchCase
    }
}

