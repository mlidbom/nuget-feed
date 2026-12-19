# Loynks

Loynks finds references to files and C# declarations in text. A chat view can turn
`Order.Save` into a link and open the method in the worktree that the message refers to.
When an edit moves the method, the same link can open its new position.

## Install

Use .NET 11 on Windows. Add the [shared NuGet feed](https://nuget.deskmancer.com/index.json)
alongside nuget.org. If you use package source mapping, map `Loynks` to the shared feed
and `Compze.*` to both sources. Add a single package reference to `Loynks`.

## Find links

```csharp
using Loynks;

var folder = Directory.GetCurrentDirectory();
var config = new SourceIndexConfig([new WatchFolderConfig(folder)]);
using var index = await SourceIndex.WatchAsync(config);
var context = index.ForDirectory(folder);

// A one-shot query needs a complete initial scan.
await index.CatchUpAsync();

var message = "See Order.Save and Purchases.cs:7:16.";
foreach (var (range, link) in await context.FindLinksAsync(message))
{
   Console.WriteLine(message[range]);
   foreach (var target in link.Resolve())
      Console.WriteLine(target.FilePath);
}
```

## Keep a view current

- Share one index across the folders you watch. Create a context for each working
  directory. A checkout includes its nested repositories, even when its own Git
  rules ignore them. An ordinary directory includes its descendants.
- `WatchAsync` checks the roots and starts indexing in the background. A view can
  scan text right away. Subscribe to `context.Changed` to schedule a rescan of
  visible text. The notification can arrive on a background thread.
- Draw the exact span using `link.Kinds`. On click, call `link.Resolve()` for the
  latest known destinations. Offer every match when the reference is ambiguous.
  C# matches respect case. File matches ignore case.
- Use `CatchUpAsync` when you need changes saved by the time of the call.
  Use `GetDiagnostics()` to inspect any files or folders that couldn't be read.
- A full local path outside the watched folders requests a background check.
  Pass variable overrides to `ForDirectory` when a message has its own `%TEMP%`.
- Use `ForAbsolutePaths()` when there is no working directory. Call `FindLinksAsync`
  once per message. A bare filename such as `after.png` can link beside an explicit
  `C:\Shots\before.png` in the same message. Keep the returned link for clicks.
  The filename alone lacks the folder supplied by the message.

Loynks stores a disposable declaration cache in the user's temporary folder.
It checks working file contents and rebuilds the set of paths at each start.

## Client specifications

Supply an `InMemorySourceIndex` wherever the application normally takes a `SourceIndex`.
Leave it empty in unrelated scenarios. It only sees data you supply, even for absolute paths.

```csharp
using var index = new InMemorySourceIndex();
index.AddFile(@"C:\Shop\Terms.md");
index.AddMethod("Shop.Order.Save", @"C:\Shop\Order.cs", line: 7);
var context = index.ForDirectory(@"C:\Shop");
var link = (await context.FindLinksAsync("Order.Save")).Single().Link;
```

`AddType` supplies a class and its namespace. Use `AddSymbol` for other declaration kinds.
`RemoveFile` removes the file and its declarations. Changes take effect immediately,
including on previously drawn links. No Git checkout or source parsing is required.
