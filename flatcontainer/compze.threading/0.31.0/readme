# Compze.Threading

Pit of success threading primitives. Impossible to forget to lock. Automatically resolves and diagnoses deadlocks, including both the involved stack traces in the exception.

## The Problem

With the tools built into the BCL:

- Nothing stops you from accessing shared state without locking. 
- Forget once and you have an intermittent bug apt to be very hard to diagnose.
- Deadlocks hang forever bringing production software to a permanent halt.

Usage requires constant vigilance. Getting it disastrously wrong is all too easy.

## Our Solutions

### Automatic Deadlock Resolution with Dual Stack Traces

Every lock acquisition in all the abstractions shown below use a LockTimeout internally when acquiring locks (default 2 minutes). When deadlocks occur the timeout elapses and we capture **both stack traces** in the exception thrown: the thread that was blocked and the thread that was blocking it. No more guessing which thread held the lock. 

> 💡 If the "winning" thread does not promptly (within 10 seconds) release the lock after the deadlock is resolved its stacktrace will not occur in the exception.

> 💡 The timeout covers taking a lock. A wait for a condition waits forever by default (`WaitTimeout.Default` is `WaitTimeout.Infinite`), since nothing says how long a wait may take in general: a worker waiting for work may rightly wait for hours. Pass a `WaitTimeout`, to the call or when creating the monitor, where a condition that never comes true should fail instead.

### `IThreadShared<T>` Make Forgetting to Lock Impossible.

```csharp
class MyThreadSafeClass
{
    readonly IThreadShared<PrivateImplementation> _inner = IThreadShared.New(new PrivateImplementation());

    void Add(string key, int value) => _inner.Locked(it => it.Add(key, value));
    int Get(string key) => _inner.Locked(it => it.Get(key));

    class PrivateImplementation{/**/}
}
```

> **💡 Note: There is no way to access the PrivateImplementation instance without acquiring the lock. This resolves whole categories of bugs in one fell swoop.**

### `IAwaitableThreadShared<T>` — Condition Waits with Read/Update Semantics

To be able to efficiently wait for shared state to reach a certain condition you need IAwaitableThreadShared instead:

```csharp
class WorkTracker
{
    readonly IAwaitableThreadShared<PrivateImplementation> _inner = IAwaitableThreadShared.New(new PrivateImplementation());

    void Add(WorkItem item) => _inner.Update(it => it.Add(item));

    void Dispose()
    {
        _inner.UpdateWhen(it => it.IsEmpty, it => it.Dispose());
    }

    class PrivateImplementation{/**/}
}
```

> **💡 `Read` declares that the code changes nothing, and `Update` that it changes the state.** That tells whoever reads the code which is which, and it lets a read skip waking the waiting conditions: only an update can make a condition true. So a change inside `Read` is forbidden: it wakes no waiting condition, which goes on waiting. Conditions must not change the state either.

> **💡 All locks are exclusive, read locks included.** `Read` declares what the code does, not that it may run alongside other reads.


## API Overview

### Simple Locking — `IThreadShared<T>`

```csharp
class MyService
{
    readonly IThreadShared<MyState> _state = IThreadShared.New(new MyState());

    public int GetValue() => _state.Locked(state => state.Value);
    public void SetValue(int value) => _state.Locked(state => state.Value = value);
}
```

One operation: `Locked`. The shared state is the lambda parameter. No way to misuse it.

### Read/Update/Wait — `IAwaitableThreadShared<T>`

```csharp
class WorkTracker
{
    readonly IAwaitableThreadShared<MyState> _state = IAwaitableThreadShared.New(new MyState());
    // or: IAwaitableThreadShared.New(new MyState(), LockTimeout.Seconds(5), WaitTimeout.Seconds(30));

    // Read under lock. Does NOT wake waiting threads.
    public int GetValue() => _state.Read(state => state.Value);

    // Update under lock and notify all waiting threads to re-evaluate their conditions
    public void SetValue(int value) => _state.Update(state => state.Value = value);  
    

    // Wait for condition to become true, then read while still holding the lock used for checking the condition
    public int AwaitReady() => _state.ReadWhen(state => state.IsReady, state => state.Value);

    // Wait for condition to become true, then update while still holding the lock used for checking the condition, then notify all waiting threads about the update before releasing the lock.
    public void ProcessWhenReady() => _state.UpdateWhen(state => state.HasWork, state => state.Process()); 

    // Wait for condition to become true
    public void AwaitDone() => _state.Await(state => state.IsDone);

    // Each waiting method has an async counterpart that holds no thread while it waits: see "Async condition waits" below
    public async Task AwaitDoneAsync() => await _state.AwaitAsync(state => state.IsDone);
}
```

### Lower-Level — `IMonitor` and `IAwaitableMonitor`

> **CRITICAL:** The `*When` methods (`TakeReadLockWhen`, `TakeUpdateLockWhen`, `ReadWhen`, `UpdateWhen`, `Await`, etc.) **release the lock while waiting** for a condition, just like `Monitor.Wait`. When the condition is met, the lock is reacquired before the method returns. This means that if you hold the lock and call a waiting method, other threads can acquire the lock during the wait. All `IAwaitableCriticalSection` implementations — including `IAwaitableMonitor` and `IAwaitableMutex` — share this behavior.

A cancelled synchronous wait restores exactly the lock levels the caller held on entry. With no outer lock, the caller can leave
while another thread still holds the critical section. If restoring outer locks times out or is interrupted, the caller has lost
those locks. Unwind the old scopes before using the protected state again. Disposing them leaves fresh acquisitions alone.
A lost update scope still wakes waiters on changes it made. A lost read scope wakes none.

Use `IAwaitableCriticalSection.Await` or `IAwaitableCriticalSection.AwaitAsync` when you only need to know that a condition
has been met. Both throw `Exceptions.AwaitingConditionTimeoutException` if the wait times out. If a timeout is an expected
outcome, `IAwaitableCriticalSection.TryAwait` and `IAwaitableCriticalSection.TryAwaitAsync` return `false` instead.

```csharp
_monitor.Await(() => _ready, waitTimeout: WaitTimeout.Seconds(5));
await _monitor.AwaitAsync(() => _ready, cancellationToken, waitTimeout: WaitTimeout.Seconds(5));
```

The condition can change again before the caller resumes. Use `IAwaitableCriticalSection.ReadWhen` or
`IAwaitableCriticalSection.UpdateWhen` to act on the state under the same lock that protected the check.

#### Async condition waits hold no thread while they wait

`IAwaitableCriticalSection.AwaitAsync`, `IAwaitableCriticalSection.TryAwaitAsync`, `IAwaitableCriticalSection.ReadWhenAsync`,
`IAwaitableCriticalSection.UpdateWhenAsync` and `IAwaitableCriticalSection.TryUpdateWhenAsync` all work this way. Releasing
an update lock lets the wait check the condition again. While the condition is false, the task stays pending without
occupying a thread. Synchronous waits on thread-pool threads can starve the pool.

```csharp
public async Task<AType> AwaitValueAsync() => await _monitor.ReadWhenAsync(() => _aField != null, () => _aField);
```

Taking the lock is still synchronous, and brief: it waits only while another holder is inside a critical section. The condition and
the function a wait runs once the condition holds run under the lock, so they are synchronous. And unlike the synchronous waits, an
async wait can't release a lock its caller already holds, because it may resume on another thread: starting one while holding the
lock fails at once.

#### Wrap all logic in existing public methods inside calls to _monitor to quickly migrate existing classes:
```csharp
class MyThreadSafe
{
    IMonitor _monitor = IMonitor.New();
    
    public void DoStuff() => _monitor.Locked(() => 
    {
        //implementation here
    });
}

class MyAwaitableThreadSafe
{
    IAwaitableMonitor _monitor = IAwaitableMonitor.New();

    public AType ReadAType() => _monitor.Read(() => _aField);
    public void UpdateSomething(AType value) => _monitor.Update(() => _aField = value);
    public AType AwaitValue() => _monitor.ReadWhen(() => _aField != null, () => _aField);

}
```

#### Lock the entire method body with a using statement. For very hot path code, where even a lambda allocation might be worth caring about.
```csharp
class MyThreadSafe
{
    IMonitor _monitor = IMonitor.New();
    
    public void DoStuff()
    {
        using var heldLock = _monitor.TakeLock();
        //implementation here
    }
}

class MyAwaitableThreadSafe
{
    IAwaitableMonitor _monitor = IAwaitableMonitor.New();

    public AType ReadAType()
    {
        using var readLock = _monitor.TakeReadLock();
        return _aField;
    }

    public void UpdateSomething(AType value)
    {
        using var updateLock = _monitor.TakeUpdateLock();
        _aField = value;
    }
    public AType AwaitValue()
    {
        using var readLock = _monitor.TakeReadLockWhen(() => _aField != null);
        return _aField;
    }
}
```
> **💡 Take*Lock operations are zero allocation, the disposables returned are reused**

#### Lock only in chosen sections of code:  Advanced/rare/risky usage:

```csharp
class RiskyExample
{
    readonly IAwaitableMonitor _monitor = IAwaitableMonitor.WithDefaultTimeout();

    public void ReadSomething()
    {
        //Unsynchronized code
        using(_monitor.TakeReadLock()) { /* read */ }
        //Unsynchronized code
    }

    public void UpdateSomething()
    {
        //Unsynchronized code
        using(_monitor.TakeUpdateLock()) { /* update, notifies waiters */ }
        //Unsynchronized code
    }

    public void WaitThenRead()
    {
        //Unsynchronized code
        using(_monitor.TakeReadLockWhen(() => ready)) { /* waits for condition, then reads */ }
        //Unsynchronized code
    }
}
```

> **💡 WARNING: Think carefully before doing this. Much of the problems with BCL primitives come right back. Profile before you assume that more granular locking is needed for performance. It is far more rare than you may think.** 

## Lazy Initialization — `LazyBX<TValue>`

A value that its factory creates the first time it is read, like `Lazy<T>` in its default thread-safety mode: the factory runs once, however many threads read the value for the first time at the same moment, and the others wait for it and get the value it created. It differs from `Lazy<T>` where `Lazy<T>` gets in the way:

- **A factory that throws runs again on the next read,** instead of its exception being cached for good.
- **A deadlock between factories throws** a `TimeoutException` after `LockTimeout.Default`, instead of hanging.
- **A factory that reads the value it is creating throws** an `InvalidOperationException`, as `Lazy<T>` does.
- **A null value is a value:** a factory that creates null runs once, as for any other value, and `IsValueCreated` tells a value created null from one not yet created.
- **An instance is one 32-byte object,** cheap enough to create by the million: it allocates no lock, but locks on itself, and only while the value is being created. So don't lock on an instance from outside: that code would share its lock.
- **It lets go of its factory once the value is created,** so the factory, and whatever it captured, can be collected.

```csharp
public class Settings
{
    readonly LazyBX<IConfigurationSection> _section = new(() => LoadTheSection());

    public IConfigurationSection Section => _section.Value;
}
```

## Awaiting without capturing the context — `caf()`

`task.caf()` in place of `task.ConfigureAwait(false)`, for a `Task`, a `ValueTask`, their generic forms, for `await using` an `IAsyncDisposable`, and for `await foreach` an `IAsyncEnumerable<T>`, with a cancellation token as `source.WithCancellation(token).caf()`. The await doesn't capture the `SynchronizationContext`, and the code after it resumes on the thread pool, also when a thread outside the pool completes the task: in an `await foreach`, each step of the loop, and the code after the loop, which awaits the disposal of its enumerator. `ConfigureAwaitBX`'s documentation says why, and what it costs an await.

```csharp
var connection = OpenConnection();
await using var _ = connection.caf();
return await connection.QueryAsync(query).caf();
```

```csharp
await foreach(var row in connection.StreamAsync(query).WithCancellation(cancellation).caf())
   Handle(row);
```

The package gives your compiler a suppressor of the .NET SDK's undisposed-object warning, CA2000, which follows an object through `ConfigureAwait(false)` and not through `caf()`. It suppresses that warning where `caf()` passes the object on, as the BCL's form would have it:

- **an object that the next statement disposes** by `await using` through `caf()`, as `connection` above;
- **an object awaited through `caf()` that its method returns** to its caller;
- **an object awaited through `caf()` that its method stores in a field or property,** as `_connection = await OpenedAsync().caf();`;
- **an object awaited through `caf()` that a `using` disposes,** as `using var pipe = await OpenedAsync().caf();`.

Every other CA2000 warning stands.

## Waiting at most so long for a task — `TryWaitAsync`

`await task.TryWaitAsync(waitTimeout)` waits, holding no thread, until the task finishes or the `WaitTimeout` expires, and returns whether the task finished. A timeout is an outcome, not a failure: nothing is thrown for it, and nothing is left running once it returns.

```csharp
var exited = process.WaitForExitAsync();
if(!await exited.TryWaitAsync(WaitTimeout.Seconds(2))) Abort();
```

- **A task that failed or was canceled has finished too:** it returns true, and throws neither. Await the task to see how it finished.
- **A `Task<TResult>` too:** once it returns true, `await task` gives the result at once.
- **A cancellation token ends the wait with an `OperationCanceledException`,** as it ends the condition waits', unless the task has finished by then.

It replaces the BCL's two ways: `task.WaitAsync(timeout)`, which throws a `TimeoutException` where a timeout is expected, and racing the task against a delay, `await Task.WhenAny(task, Task.Delay(timeout))`, which leaves the delay's timer running once the task has won, as the .NET SDK's warning CA2027 points out.

## Running work on another thread — `Task.RunOnThreadPoolAsync` and `Task.RunOnDedicatedThreadAsync`

Two static members of `Task`, written as `Task.Run` is, in `Compze.Threading.Tasks`:

```csharp
var found = await Task.RunOnThreadPoolAsync(() => NotesFoundBy(search));
var acquired = await Task.RunOnDedicatedThreadAsync(() => mutex.WaitOne(timeout));
```

- **`Task.RunOnThreadPoolAsync` runs work on a thread-pool thread, never on the caller's thread.** `Task.Run` runs it on the caller's thread when a thread-pool thread starts it and at once waits for it synchronously, with `Wait()`, `Result`, `GetAwaiter().GetResult()` or `Task.WaitAll`, with no timeout and no cancellation token: the wait runs the work itself, inline, about 4 times in 5. Code that takes a lock on another thread, to show that the caller's lock keeps it out, then takes it on the caller's own thread, where the lock lets it in. For async work, the task completes as the whole async work does.
- **`Task.RunOnDedicatedThreadAsync` runs blocking work on a thread of its own,** so that it holds no thread-pool thread while it blocks: the pool adds threads slowly, and every pool thread parked in a blocking wait leaves one fewer for every async continuation in the process. The code after an await of its task runs on the thread pool, never on that thread, which ends once its work is done. Async work is refused at compile time: only its part before the first await would run on that thread.

## The thread pool's state in one line — `ThreadPool.DescribeState()`

`ThreadPool.DescribeState()`, in `Compze.Threading`, gives the pool's threads, its pending and completed work items, its worker and IO thread limits and how many are free, and the processor count, in one line for the message of a wait that timed out: no free workers with work pending says the work waited for couldn't get a thread to run on.
