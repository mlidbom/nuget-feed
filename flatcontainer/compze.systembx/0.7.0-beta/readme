# Compze.SystemBX

**Small conveniences over .NET's base class library.** Each reads better than the BCL's way of doing the same, or does what the
BCL doesn't. They have no dependencies between them to learn, and their API is kept stable.

Up to 0.4.0-beta it was the package Compze.SystemCE. It is a bux, our word for a library of beautifying, simplifying extensions
for another library, used beside it, and BX marks one: `StringBX` holds the conveniences for `string`.

## String comparisons that say how they compare

.NET's `StartsWith`, `IndexOf` and others of a string compare by the current culture's rules, unless given a `StringComparison`,
and the analyzers ask for one at each call. These say it in their name:

```csharp
using Compze.SystemBX;

path.StartsWithOrdinal("/api/");             // path.StartsWith("/api/", StringComparison.Ordinal)
path.LastIndexOfOrdinal('/');                // also IndexOfOrdinal, ContainsOrdinal, EndsWithOrdinal, ReplaceOrdinal…
header.EqualsOrdinalIgnoreCase("Content-Type");
name.ToLowerInvariantIntentional();          // lower case as the form wanted, such as for a file name: not to compare
```

## Formatting and parsing by the invariant culture, saying so in the call

A plain `$"…"`, `ToString()` or `Parse(text)` formats and reads numbers and dates by the current culture's rules, so a file name, a key
or a log line changes with the machine: `1,5` in Sweden, the day before the month in Britain. The analyzers ask for a culture at each
call. These say it in their name:

```csharp
using System.Globalization;
using Compze.SystemBX;
using Compze.SystemBX.TextBX;
using static Compze.SystemBX.StringBX;

var key = Invariant($"focus:{size.Width}x{size.Height}:r{radius:0}");   // string.Create(CultureInfo.InvariantCulture, $"…")
var shown = InCurrentCulture($"{count} windows moved");                 // for text people read
var argument = workerCount.ToStringInvariant();                         // any IFormattable: int, long, double, DateTime, TimeSpan…
var hex = vendorId.ToStringInvariant("X4");
var count = long.ParseInvariant(text);                                  // any IParsable<T>
if(long.TryParseInvariant(text, out var parsed)) { }                    // false, not an exception, for text that isn't a long
var id = int.ParseInvariant(text, NumberStyles.HexNumber);              // with number styles: any INumberBase<T>
var start = DateTime.ParseExactInvariant(text, "dd MMM yyyy HH:mm");    // also DateTimeOffset, DateOnly and TimeOnly
if(DateOnly.TryParseExactInvariant(text, "yyyy-MM-dd", out var day)) { }
report.AppendLineInvariant($"{name}: {elapsed.TotalMilliseconds:F2} ms");
```

`Invariant($"…")` allocates only the string it returns, where `FormattableString.Invariant($"…")` also allocates a
`FormattableString` and boxes each value.

## Time spans and integer sequences that read as they would be said

```csharp
var timeout = 5.Seconds();                   // TimeSpan.FromSeconds(5)
foreach(var day in 1.Through(7)) { }         // 1, 2, 3, 4, 5, 6, 7
foreach(var index in 0.Until(count)) { }     // 0 up to count - 1
foreach(var even in 0.By(2).Through(10)) { } // 0, 2, 4, 6, 8, 10
```

## A conversion to UTC that refuses a time of unspecified kind

`DateTime.ToUniversalTime()` takes a time whose `Kind` is `Unspecified` to be local, so a time read without its kind, from a file
or a database, is silently shifted by the machine's offset from UTC. This throws for it instead:

```csharp
using Compze.SystemBX;

var stored = written.ToUniversalTimeRequiringKind();   // written.ToUniversalTime(), or an ArgumentException when written.Kind is Unspecified
```

## Value equality for a list

A record compares `ImmutableValueEqualityList<T>` members by their items in order, with no `Equals` written by hand.
System.Text.Json reads and writes the list as a JSON array. The items use your serializer options. No converter registration is needed.

```csharp
using System.Text.Json;
using Compze.SystemBX.CollectionsBX.GenericBX;

var tags = new Tags(["red", "green"]);
var json = JsonSerializer.Serialize(tags); // {"Names":["red","green"]}
Console.WriteLine(JsonSerializer.Deserialize<Tags>(json) == tags); // True

record Tags(ImmutableValueEqualityList<string> Names);
```

If you use a source-generated `JsonSerializerContext`, include the item type too. For this example add
`[JsonSerializable(typeof(string))]` alongside `[JsonSerializable(typeof(Tags))]`. The converter factory requires dynamic code.

## Every step of a teardown, and every failure

`FailureGatherer` runs each step whatever the steps before it threw, then throws their failures: a single one as itself, several as
one `AggregateException`.

```csharp
FailureGatherer.RunEach("The host failed both to stop and to release its connections.",
                        StopListening,
                        ReleaseConnections);
```

## And more

- `Join()` and `Join(separator)` at the end of a chain of strings.
- `GetOrAdd` and `GetOrAddNewValue` on any `IDictionary<TKey, TValue>`.
- `CartesianProduct()`: every combination that takes one item from each list.
- `Environment.PhysicalCoreCount`: the physical cores the process may run on, where `Environment.ProcessorCount` counts hardware threads.
- `SimpleObservable<T>`, a lock-free `IObservable<T>`, and `Subscribe(onNext)` with a lambda.
- `Disposable`, which runs an action when it is disposed, and `ScopedChange.Enter(onEnter, onDispose)`.
