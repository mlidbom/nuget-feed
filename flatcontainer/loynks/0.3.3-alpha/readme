# Loynks

Loynks finds references to files and C# declarations in text. A chat view can turn
`Order.Save` into a link and open the method in the worktree that the message refers to.
When an edit moves the method, the same link can open its new position.

## Install

Use .NET 11 on Windows. Add the [shared NuGet feed](https://nuget.deskmancer.com/index.json)
alongside nuget.org. If you use package source mapping, map `Loynks` to the shared feed
and `Compze.*` to both sources. Add a single package reference to `Loynks`.

The package includes its own Windows build of libgit2. Relative worktrees work
without configuring Git in the application. An application that also uses
LibGit2Sharp can keep its own version and settings.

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
foreach (var reference in await context.FindLinksAsync(message))
{
   Console.WriteLine(message[reference.Range]);
   foreach (var match in reference.ResolveAll())
   {
      Console.WriteLine($"{message[match.Range]} in {match.Root} (local: {match.IsLocal})");
      foreach (var destination in match.Destinations)
         Console.WriteLine(destination.FilePath);
   }
}
```

## Read a reference across worktrees

`ILinkContext.FindLinksAsync` returns the longest matches across the folders of one
`Loynks.SourceIndex`. Suppose a message says `NewOrder.Save`. One checkout declares
`NewOrder.Save` and the current checkout still declares `OldOrder.Save`.

- `IReference.Text` covers the whole qname. `IReference.Kinds` describes its whole matches.
- `IReference.LocalLinks` keeps the current checkout’s links. In this example that is the
  method part alone. Flattening the local links in message order gives the previous scan result.
- `IReference.ResolveAll()` returns both matches. Each `Loynks.ReferenceMatch` gives the
  original message range, root, locality and destinations. All ranges use the original message,
  including when a match covers only part of the reference.

A namespace opens at one declaration per checkout. The shortest relative path wins, then
ordinal path order and source position. Distinct namespaces sharing a suffix remain distinct.

## Keep a view current

- Share one index across the folders you watch. Create a context for each working
  directory. A checkout includes its nested repositories, even when its own Git
  rules ignore them. An ordinary directory includes its descendants.
- `SourceIndex.WatchAsync` checks the roots and starts indexing in the background. A view can
  scan text right away. Subscribe to `ILinkContext.Changed` to rescan visible text when any
  watched folder changes what links. The notification can arrive on a background thread.
- Keep the returned `Loynks.IReference` with the text. On click, use `IReference.ResolveAll()`
  for all matches or `ILink.Resolve()` on a local link. `ILinkContext.Resolve` still looks up a
  whole spelling locally. Offer every match when the reference is ambiguous.
  C# matches respect case. File matches ignore case.
- Use `SourceIndex.CatchUpAsync` when you need changes saved by the time of the call.
  Use `SourceIndex.GetDiagnostics()` to inspect any files or folders that couldn't be read.
- A full local path outside the watched folders requests a background check.
  Pass variable overrides to `SourceIndex.ForDirectory` when a message has its own `%TEMP%`.
- Use `SourceIndex.ForAbsolutePaths()` when there is no working directory. Call `ILinkContext.FindLinksAsync`
  once per message. A bare filename such as `after.png` can link beside an explicit
  `C:\Shots\before.png` in the same message. Keep the returned link for clicks.
  The filename alone lacks the folder supplied by the message.

Loynks stores a disposable declaration cache in the user's temporary folder.
It checks working file contents and rebuilds the set of paths at each start.

## Client specifications

Supply a `Loynks.InMemorySourceIndex` wherever the application normally takes a `Loynks.SourceIndex`.
Leave it empty in unrelated scenarios. It only sees data you supply, even for absolute paths.

```csharp
using var index = new InMemorySourceIndex();
index.AddFile(@"C:\Shop\Terms.md");
index.AddMethod("Shop.Order.Save", @"C:\Shop\Order.cs", line: 7);
var context = index.ForDirectory(@"C:\Shop");
var reference = (await context.FindLinksAsync("Order.Save")).Single();
var localLink = reference.LocalLinks.Single().Link;
```

`InMemorySourceIndex.AddType` supplies a class and its namespace. Use `InMemorySourceIndex.AddSymbol` for other declaration kinds.
`InMemorySourceIndex.RemoveFile` removes the file and its declarations. Changes take effect immediately,
including on previously drawn links. No Git checkout or source parsing is required.

## Building Loynks from source

The first build needs PowerShell 7 and the Visual Studio C++ tools with CMake.
`Build-Git.ps1` downloads the pinned upstream libgit2 source, checks its SHA-256
and builds the local architecture. Later builds reuse the result under `obj`.
CI builds x64, x86 and ARM64 for the release package. The package includes the
corresponding source and license in `libgit2/`.

The specifications create real worktrees with Git 2.48 or later.
