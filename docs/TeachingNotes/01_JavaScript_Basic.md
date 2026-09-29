JavaScript Basics — Teaching Notes
Notes
JavaScript (JS) is a high-level, interpreted, dynamically-typed programming language standardized under ECMAScript. It runs in browsers (via engines like V8, SpiderMonkey, JavaScriptCore) and on servers (via Node.js, Deno, Bun). It is the only language natively supported by all major browsers, making it the foundation of interactive web development.

Originally created in 1995 by Brendan Eich at Netscape in 10 days, JavaScript has evolved from a simple scripting language into a general-purpose language powering frontend, backend, mobile, desktop, and even ML applications.

Where JavaScript runs:

Browser: DOM manipulation, events, fetch, Web APIs

Server: Node.js with filesystem, network, and process access

Mobile/Desktop: React Native, Electron, Ionic

Edge/Embedded: Cloudflare Workers, IoT

Execution model: Single-threaded, event-driven, non-blocking I/O via the event loop.

Concepts and Terminologies
Term	Meaning
ECMAScript	The specification that defines JavaScript's syntax and semantics
Engine	Program that executes JS (V8, SpiderMonkey)
Runtime	Engine + APIs (browser or Node.js)
Hoisting	Declarations moved to top of scope before execution
Scope	Global, function, block
Closure	Function retaining access to its lexical scope
Prototype	Object from which others inherit properties
Event Loop	Mechanism that processes async callbacks
Microtask	High-priority async task (Promises)
Macrotask	Lower-priority task (setTimeout, I/O)
IIFE	Immediately Invoked Function Expression
Strict Mode	"use strict" — disallows unsafe patterns
Transpiler	Converts modern JS to older syntax (Babel)
Bundler	Combines modules into one file (Webpack, Vite)
Polyfill	Code that adds missing features to old environments
Practical Guides
Guide 1: Variables and Types
js
const name = "Alice";      // string, cannot reassign
let age = 30;              // number, can reassign
var legacy = true;         // avoid in modern code

// Template literals
console.log(`Hello, ${name}! You are ${age}.`);

// Type checking
typeof name;      // "string"
typeof age;       // "number"
typeof null;      // "object" (historical bug)
Array.isArray([]); // true
Guide 2: Functions
js
// Declaration (hoisted)
function add(a, b) { return a + b; }

// Expression
const sub = function(a, b) { return a - b; };

// Arrow (no own `this`)
const mul = (a, b) => a * b;

// Default parameters
function greet(name = "World") {
  return `Hello, ${name}`;
}

// Rest & spread
function sum(...nums) { return nums.reduce((a, b) => a + b, 0); }
const arr = [1, 2, 3];
console.log(sum(...arr));
Guide 3: Objects and Arrays
js
const user = { name: "Bob", age: 25, role: "dev" };

// Destructuring
const { name, role } = user;

// Spread
const updated = { ...user, age: 26 };

// Array methods
const nums = [1, 2, 3, 4, 5];
nums.map(n => n * 2);              // [2,4,6,8,10]
nums.filter(n => n % 2 === 0);     // [2,4]
nums.reduce((a, b) => a + b, 0);   // 15
Guide 4: Async Programming
js
// Promise
function fetchUser(id) {
  return fetch(`/api/users/${id}`).then(r => r.json());
}

// Async/Await
async function load() {
  try {
    const user = await fetchUser(1);
    console.log(user);
  } catch (err) {
    console.error("Failed:", err);
  }
}

// Parallel
const [a, b] = await Promise.all([fetchUser(1), fetchUser(2)]);
Guide 5: DOM Manipulation
js
const btn = document.querySelector("#myBtn");
const output = document.querySelector(".output");

btn.addEventListener("click", () => {
  output.textContent = "Clicked!";
  output.classList.add("active");
});

// Create elements
const li = document.createElement("li");
li.textContent = "New item";
document.querySelector("ul").appendChild(li);
Guide 6: Modules
js
// math.js
export const PI = 3.14159;
export function square(x) { return x * x; }
export default function cube(x) { return x ** 3; }

// app.js
import cube, { PI, square } from "./math.js";
Guide 7: Error Handling
js
try {
  JSON.parse("{bad json}");
} catch (err) {
  console.error(err.name, err.message);
} finally {
  console.log("Done");
}
40 Questions and Answers
1. What is JavaScript?
A high-level, interpreted programming language primarily used for interactive web pages, now also for servers, mobile, and desktop.

2. Difference between let, const, and var?
var is function-scoped and hoisted; let and const are block-scoped. const cannot be reassigned; let can.

3. What is hoisting?
JavaScript moves declarations (var, function declarations) to the top of their scope before execution.

4. What is a closure?
A function that remembers variables from its outer scope even after the outer function has returned.

5. Explain this in JavaScript.
this refers to the object that is executing the current function. Its value depends on how the function is called.

6. What is the difference between == and ===?
== compares after type coercion; === compares value and type strictly.

7. What is the event loop?
A mechanism that processes tasks and microtasks, allowing non-blocking asynchronous execution despite JS being single-threaded.

8. What is a Promise?
An object representing the eventual completion or failure of an async operation. States: pending, fulfilled, rejected.

9. Difference between Promise and async/await?
async/await is syntactic sugar over Promises, making async code look synchronous.

10. What is a callback?
A function passed as an argument to another function, executed later.

11. What is callback hell?
Deeply nested callbacks that are hard to read; solved with Promises or async/await.

12. What is the difference between null and undefined?
undefined means a variable has no assigned value; null is an intentional absence of value.

13. What is NaN?
"Not a Number" — a numeric type value returned when a math operation fails. Use Number.isNaN() to test.

14. What is an arrow function?
A shorter function syntax that does not bind its own this.

15. Difference between map, filter, and reduce?
map transforms each element; filter keeps elements matching a test; reduce accumulates into a single value.

16. What is the spread operator?
... expands iterables into individual elements or copies object properties.

17. What is destructuring?
Syntax to extract values from arrays or objects into variables.

18. What is the difference between shallow and deep copy?
Shallow copies only the top level; deep copies duplicate all nested structures. Use structuredClone() for deep copies.

19. What is a template literal?
A string using backticks that supports interpolation and multiline.

20. What is strict mode?
"use strict" enables stricter parsing and error handling, preventing common bugs.

21. Difference between forEach and map?
forEach executes a function per element and returns undefined; map returns a new array.

22. What is a higher-order function?
A function that takes or returns another function (e.g., map, filter).

23. What is the prototype chain?
A mechanism by which objects inherit properties from other objects.

24. What are ES6 features?
Let/const, arrow functions, template literals, destructuring, modules, classes, Promises, spread/rest.

25. What is the purpose of use strict?
Prevents accidental globals, silent errors, and disallows unsafe features.

26. What is event bubbling?
Events propagate from the target element up through its ancestors.

27. What is event delegation?
Attaching a listener to a parent to handle events from children via bubbling.

28. What is preventDefault vs. stopPropagation?
preventDefault stops default browser behavior; stopPropagation halts bubbling.

29. What is the DOM?
The Document Object Model — a tree representation of an HTML document.

30. Difference between querySelector and getElementById?
querySelector uses CSS selectors and returns first match; getElementById is faster but only matches IDs.

31. What is a pure function?
A function with no side effects that returns the same output for the same input.

32. What is currying?
Transforming a function with multiple args into a chain of functions each with one arg.

33. What is memoization?
Caching a function's result based on inputs to avoid recomputation.

34. What is debouncing?
Delaying function execution until input stops for a specified time.

35. What is throttling?
Limiting function execution to at most once per specified time interval.

36. What is the difference between Object.freeze and Object.seal?
freeze prevents adding/removing/modifying properties; seal prevents adding/removing but allows modification.

37. What are WeakMap and WeakSet?
Collections with weak references allowing garbage collection of keys/values.

38. What is a generator function?
A function declared with function* that can pause with yield and resume.

39. What is Symbol?
A primitive type used to create unique property keys.

40. What is tree shaking?
Bundler optimization that removes unused code from the final build.


