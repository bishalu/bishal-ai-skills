# Making a slow test suite fast: how to find the minutes your tests waste

*Most of a slow suite isn't spent testing anything. Here's how to see where your minutes go, and get them back without losing a check.*

Picture a café where every coffee takes ten minutes. The owner buys a faster machine, and the coffee still takes ten minutes, because between two orders somebody has to wash a cup. Now the café has a faster machine and the same queue at the door.

![A small coffee machine, a bigger and faster one beside it, and the same five dirty cups waiting on the shelf below.](images/counter.js)

It's tempting to fix a test suite the same way. Your tests get slow, so you rent a bigger build machine, and for a week or two it feels better. But a bigger machine only speeds up the part where your code is running, and in a slow suite that's often the smallest part.

I'll use a small ordering app called Ferry as the example. Its suite had 412 tests and took 14 minutes, so people had stopped running it before they pushed. Now it takes 3 minutes, on the same machine, and this is how you can do the same with yours.

## Most of your suite's minutes aren't spent testing

A test does three things: it sets something up, it runs your code, and it checks the result. Only the last two are testing. When you time them apart, you usually find that the setup and the waiting take most of the run, and no faster processor will shorten a wait.

That leaves two questions: where do your minutes go, and how do you take them out without losing what the tests protect?

## Sort the minutes before you buy a faster machine

Most test runners can list their slowest tests. Ask yours for that list, and for each slow test write down what it was doing for most of its time. When I did this for Ferry, all 840 seconds fell into five groups:

| Where they go | Example | What to do | Seconds |
|---|---|---|---|
| Real work | Reading a large file | Leave it | 140 |
| Fixed waits | Sleeping for two seconds | Wait for the event | 310 |
| Repeated setup | A new database each | Share and undo | 260 |
| Other people's servers | The payment sandbox | Record the reply | 90 |
| The same thing twice | Two tests, one rule | Delete one | 40 |

Your numbers will be different, but look closely at the second row. The biggest group wasn't slow code at all. It was tests that had been told to sit still for two seconds, in case the app needed that long, and most of the time the app had finished in a few milliseconds.

To try this on your own suite, take the 20 slowest tests and sort only those. They usually hold most of the time, and the list is short enough to read before lunch. Then begin with the biggest group, because one fix there often repeats across dozens of tests.

## Wait for the event, not the clock

A fixed wait is a guess. If you guess too low, the test fails on a busy day, and if you guess too high, you pay for it on every run. So people guess high, and then somebody raises it again after the next failure. The way out is to stop guessing, and let the app tell your test when it's done:

![The test places an order with the app. The app writes the order down and announces that it is saved, and the test checks the order at that moment.](images/event.js)

*The test never sleeps. It asks, it hears that the order is saved, and it checks.*

In Ferry, the app already announced every saved order, because the kitchen screen needed to know. The tests simply weren't listening. Once they did, a test that used to sleep for two seconds finished in about 30 milliseconds, and it still failed after five seconds if the announcement never came.

If your app doesn't announce anything, you can check for the result every few milliseconds, with a limit at the end, as in the [whole file](LINK). It's less tidy, but it takes one helper function, and you can put it in place this afternoon:

```python
def wait_for(check, limit=5):
    end = time.monotonic() + limit
    while not check():
        assert time.monotonic() < end, "never happened"
```

## Share the setup, and undo it after each test

The next group is work that your tests repeat because nobody wanted them to get in each other's way. In Ferry, 130 tests each built a new database, filled it with the same menu, used it once and threw it away. That took two seconds every time, and the menu never changed.

You want each test to start clean, but you don't need a new database for that. Build it once, and run each test inside a transaction that is undone at the end:

![At first every test builds a database and throws it away. Later the tests share one database through a transaction that is undone each time.](images/setup.js)

*The database is built once. Each test gets a clean copy by undoing the last one.*

This only works if your code doesn't commit behind the test's back, and a few of Ferry's did. Those tests kept their own database, and that was fine, because there were six of them. You don't have to move every test to get the time back.

## Stop calling other people's servers

Some of your slow tests may not be yours at all. Ferry had 47 tests that called the payment company's sandbox, and each call took almost two seconds. When the sandbox was down, the whole suite failed, although nothing in Ferry was broken.

You can record the reply once, save it as a file, and let the test read the file from then on:

![A call to the payment sandbox took 1,900 milliseconds and a recorded reply takes 10, drawn as 190 dots against one.](images/calls.js)

*The same test, first with the real sandbox and then with a recorded reply.*

A recording has one weakness, and it's worth a little work. If the payment company changes its replies, your recording doesn't know, and your tests keep passing against a reply that nobody sends anymore. So keep one test that calls the real server, run it at night, and let it compare what comes back with the file.

![When the payment server is down, the recording answers and the tests go on. When its replies change, the nightly comparison stops the release.](images/recording.js)

*One recording for speed, and one nightly test to keep it honest.*

## Break the code on purpose

A bathroom scale that shows the same number every morning is telling you one of two things. Either your weight hasn't changed, or the needle is stuck.

A fast suite has the same problem. The suite was passing, so it was easy to believe that nothing had been lost, but a suite that checks nothing passes too. With a scale you pick up something heavy and look again. With a test suite, you have to put the bugs in yourself.

Take a copy of your code, put one small bug in it, and run the suite to see whether any test fails. Turn a plus into a minus, skip a check, or let a date slip by one day. Then make a fresh copy for the next bug, so that you always know which one was caught.

I planted 20 bugs this way and 18 were caught. The old suite had caught the same 18, so the faster one had lost nothing. The two that got through were already getting through before, and one of them rounded every total down by a cent.

![Three planted bugs. A missing minus sign and a late date are caught by the suite. A rounding error goes straight through.](images/bugs.js)

*Plant a bug and see whether your tests notice.*

Planted bugs only test what you think to break, so choose some from your own history as well. Look up the last five bugs that reached your users, put them back one at a time, and see whether the suite would stop them today. If it wouldn't, you've found a better use for the time you just saved.

## What no timer will tell you

A list of slow tests can't tell you which tests are worth having. Two tests may look alike and protect different things, and only somebody who knows the product can say whether one of them should go. In Ferry that meant reading about 30 pairs, and deleting the 19 that really were the same.

You also have to decide how fast is fast enough. A suite that takes 3 minutes gets run before every push, and making it 2 wouldn't change what anybody does. When you reach the point where people stop avoiding it, your time is better spent on the bugs it misses.

## From 14 minutes to 3

When I timed Ferry's suite again, it took 180 seconds. The real work still took 140 of them, exactly as before, and everything else together took 40.

![Of 84 blocks of ten seconds, 14 were real work and 70 were waste. After the changes the same 14 are left, with 4 of waste, and 66 are gone.](images/minutes.js)

*The same suite on the same machine, before and after.*

The machine is the one Ferry always had. What's changed is that people run the tests before they push, because it takes less time than getting a coffee.

So the next time your suite feels slow, don't look at faster machines just yet. Ask it where the minutes went. If most of them went to waiting, a faster machine will only wait faster.
