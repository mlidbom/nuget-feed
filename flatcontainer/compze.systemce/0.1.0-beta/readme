# Compze.SystemCE

**Small conveniences over .NET's base class library.** Each reads better than the BCL's way of doing the same, or does what the
BCL doesn't. They have no dependencies between them to learn, and their API is kept stable.

## String comparisons that say how they compare

.NET's `StartsWith`, `IndexOf` and others of a string compare by the current culture's rules, unless given a `StringComparison`,
and the analyzers ask for one at each call. These say it in their name:

```csharp
using Compze.SystemCE;

path.StartsWithOrdinal("/api/");             // path.StartsWith("/api/", StringComparison.Ordinal)
header.EqualsOrdinalIgnoreCase("Content-Type");
name.ToLowerInvariantIntentional();          // lower case as the form wanted, such as for a file name: not to compare
```

## Time spans and integer sequences that read as they would be said

```csharp
var timeout = 5.Seconds();                   // TimeSpan.FromSeconds(5)
foreach(var day in 1.Through(7)) { }         // 1, 2, 3, 4, 5, 6, 7
foreach(var index in 0.Until(count)) { }     // 0 up to count - 1
foreach(var even in 0.By(2).Through(10)) { } // 0, 2, 4, 6, 8, 10
```

## Value equality for a list

A record or class holding an `ImmutableValueEqualityList<T>` equals another holding equal items in the same order, with no `Equals`
written by hand, which an array, a `List<T>` or an `ImmutableArray<T>` member doesn't give it:

```csharp
using Compze.SystemCE.CollectionsCE.GenericCE;

record Tags(ImmutableValueEqualityList<string> Names);

new Tags(["red", "green"]) == new Tags(["red", "green"]); // true
```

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
- `ParseInvariant` and `ToStringInvariant()` of an `int`, by the invariant culture.
- `GetOrAdd` and `GetOrAddNewValue` on any `IDictionary<TKey, TValue>`.
- `CartesianProduct()`: every combination that takes one item from each list.
- `Environment.PhysicalCoreCount`: the physical cores the process may run on, where `Environment.ProcessorCount` counts hardware threads.
- `SimpleObservable<T>`, a lock-free `IObservable<T>`, and `Subscribe(onNext)` with a lambda.
- `Disposable`, which runs an action when it is disposed, and `ScopedChange.Enter(onEnter, onDispose)`.
