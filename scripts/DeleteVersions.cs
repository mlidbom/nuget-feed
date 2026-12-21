#:package SleetLib@8.1.0
// Deletes the versions named on standard input, one "<id> <version>" a line, from a Sleet feed, in one commit.
// `sleet delete` deletes one version a run, reading the whole feed and rewriting its indexes each time: on 2026-12-12, on
// a workstation, it deleted 20 versions in 77 s. This reads and rewrites them once, however many versions go: it deleted
// a week's prune, 1,284 versions, in 11 s.
// Usage: dotnet run DeleteVersions.cs -- <sleet.json> <source name> < versions.txt
using NuGet.Common;
using NuGet.Packaging.Core;
using NuGet.Versioning;
using Sleet;

if (args.Length != 2) throw new ArgumentException("Usage: DeleteVersions.cs <sleet.json> <source name> < versions.txt");
var (configPath, sourceName) = (args[0], args[1]);

var versions = new List<PackageIdentity>();
while (Console.In.ReadLine() is { } line)
{
    if (string.IsNullOrWhiteSpace(line)) continue;
    var idAndVersion = line.Split(' ', StringSplitOptions.RemoveEmptyEntries);
    if (idAndVersion.Length != 2) throw new FormatException($"Expected '<id> <version>', found: {line}");
    versions.Add(new PackageIdentity(idAndVersion[0], NuGetVersion.Parse(idAndVersion[1])));
}
if (versions.Count == 0) return 0;

var log = new ConsoleLog();
var settings = LocalSettings.Load(configPath);
using var cache = new LocalCache();
var feed = await FileSystemFactory.CreateFileSystemAsync(settings, cache, sourceName, log)
           ?? throw new ArgumentException($"{configPath} names no source {sourceName}");
return await DeleteCommand.DeletePackagesAsync(settings, feed, versions, reason: "", force: false, log) ? 0 : 1;

/// <summary>Writes Sleet's messages from minimal on, as the sleet command does by default.</summary>
sealed class ConsoleLog : LoggerBase
{
   public override void Log(ILogMessage message)
   {
      if (message.Level >= LogLevel.Minimal) Console.WriteLine(message.Message);
   }

   public override Task LogAsync(ILogMessage message)
   {
      Log(message);
      return Task.CompletedTask;
   }
}
