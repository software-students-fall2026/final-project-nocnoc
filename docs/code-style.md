# Code style

Write code so a tired teammate can read it top to bottom without stopping. This adds to PEP 8 and black. It does not replace them.

## Shape

- One job per function and per file. A function is at most 15 lines of code, not counting blank lines. If it is longer, name the parts and split it.
- Nest at most two levels. Use an early `return` to get the odd case out of the way.
- One statement per line. No `a and b or c`, no walrus, no `lambda` except as a sort key.
- A comprehension has one `for`, at most one `if`, and fits on one line. Otherwise write a loop.
- Turn a complex expression into a named helper. Split out a part when it has its own job and a name that says more than its body, even if one function calls it. Inline a helper whose name only repeats its body.
- Return a value instead of changing one passed in. Never use a mutable default argument. Default to `None`.
- Make the smallest change that works.
- Keep input and output (database, HTTP, files) in thin functions. Test the logic with plain data.
- A little repeated code beats a helper that keeps gaining flags. Inline it back.

## Spacing

Blank lines show the steps of a function, the way paragraphs show the steps of an essay.

- Two blank lines between top-level functions. One between the steps inside a function: get the input, check it, do the work, return.
- One blank line before the final `return`, unless the function is three lines or fewer.
- Imports in three groups: standard library, packages, our own code.
- A file reads top-down: imports, constants, then the big idea first and the small helpers after.

## Names

- A function is a verb: `count_late_papers`, `stamp_paper`. Data is a noun: `late_papers`, `stamp`.
- A yes-or-no value starts with `is_`, `has_` or `can_`. Put the unit in the name: `seconds_left`.
- Plural for a list, singular for one item. No abbreviations, and no single letters except `i` in a tiny loop.
- No magic numbers. Name each one at the top of the file: `PATIENCE_AT_START = 5`.

## Functions, data and classes

- Logic is pure functions that take values and return values: `score_stamp(stamp, answer_key)`.
- Data is a dict, a YAML file or a pydantic model. A pydantic model is the only class we write by default.
- Write another class only when it holds changing state and has several methods that use it. Never inherit.
- A Flask route reads the request, calls one function and returns the result, in at most 10 lines. Scoring, rules and endings never live in a route.
- No decorators of our own except `login_required` and pytest fixtures. No metaclasses, no `__getattr__`.
- Skip type hints. Pydantic carries the types.

## Comments and errors

- A comment gives a reason the code cannot show, such as a bug it works around. It never says what the next line does.
- Every module, class and function has a docstring, as the course asks, following PEP 257. One line when one is enough, and for a function in the imperative: what it does, or why, never its name again in other words. A test function needs none, because its name says what it checks. pylint enforces this.
- A hard regular expression gets a plain name, `re.VERBOSE`, and a short note on each part.
- Catch the one error you expect. Never `except Exception` or a bare `except`. Never swallow an error.

## By tool

Pitfalls for each package are in [library-rules.md](library-rules.md). These are habits.

- **Flask.** Create the app only in `create_app()`. Create any extension with no app at the top of a file, and call `init_app(app)` inside the factory. Use `current_app`, never import the app. One blueprint for each area. Put `login_required` and the ownership check on the route itself, where they can be seen, never in hidden config. Choose settings before the app is built, and pass a test config as a dict.
- **Edges.** Check outside data where it enters: the form, the upload, the YAML file. Inside, trust it.
- **Jinja.** One `base.html` with blocks. Repeated markup is a macro. A piece htmx swaps is its own small file. Work things out in Python. A template shows values and does not calculate.
- **htmx.** Put the `hx-*` attributes on the element they change, so looking at it shows what it does. Endpoints return HTML, never JSON. State lives on the server or in the page. Only visual state, like an open menu, lives in JavaScript.
- **MongoDB.** Keep together what is read together, so the story run is inside the player. Never embed a list that can grow without a limit.
- **pydantic and YAML.** `frozen=True` on content that never changes. Never write your own `__init__` on a model. Quote YAML strings that look like another type: `"no"`, `"null"`, `"9.3"`, `"007"`. One file for each story, with the same key order in every entry.
- **pytest.** A fixture makes one change and cleans up after `yield`. Shared fixtures live in `conftest.py` and are never imported. A fixture that returns a function builds many similar objects. See [testing.md](testing.md).
- **CSS.** Order: variables, element styles, small helpers, page parts, components. Low-specificity classes such as `.paper`, never `main article p.paper`. Variations are data attributes: `[data-state="stamped"]`.
- **JavaScript.** `const` unless it changes, never `var`, `===` only, one declaration per line, plain function declarations. No `else` after an `if` that returns.

## Example

Hard to read:

```python
def f(p, s):
    return (0 if p.get("a") else 10 if p["d"] == s["d"] else 0)
```

Easy to read:

```python
POINTS_FOR_MATCH = 10


def score_policy_points(stamp, policy_says):
    if stamp.get("is_automatic"):
        return 0

    if stamp["decision"] != policy_says["decision"]:
        return 0

    return POINTS_FOR_MATCH
```

## Sources

[Google Python Style Guide](https://google.github.io/styleguide/pyguide.html), Brett Slatkin's [Effective Python](https://effectivepython.com/), Jack Diederich's [Stop Writing Classes](https://pyvideo.org/pycon-us-2012/stop-writing-classes.html), Hynek Schlawack on [subclassing](https://hynek.me/articles/python-subclassing-redux/), the Flask [application factory](https://flask.palletsprojects.com/en/stable/patterns/appfactories/) docs, Miguel Grinberg's [application structure](https://blog.miguelgrinberg.com/post/the-flask-mega-tutorial-part-xv-a-better-application-structure), [Locality of Behaviour](https://htmx.org/essays/locality-of-behaviour/), [Hypermedia Systems](https://hypermedia.systems/), MongoDB [data modeling](https://www.mongodb.com/docs/manual/data-modeling/), Brian Okken's [Python Testing with pytest](https://pragprog.com/titles/bopytest2/python-testing-with-pytest-second-edition/), MDN on [CSS](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Styling_basics/Organizing) and [JavaScript](https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Code_style_guide/JavaScript), Brandon Rhodes on the [clean architecture](https://rhodesmill.org/brandon/slides/2014-07-pyohio/clean-architecture/), Sandi Metz on [the wrong abstraction](https://sandimetz.com/blog/2016/1/20/the-wrong-abstraction), Armin Ronacher on [agentic coding](https://lucumr.pocoo.org/2025/6/12/agentic-coding/), Kent Beck on [augmented coding](https://newsletter.kentbeck.com/p/augmented-coding-beyond-the-vibes), Anthropic's [prompting guide](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-4-best-practices), Lauren Tan's [pstack](https://github.com/cursor/plugins/tree/main/pstack) and the [Airflow AGENTS.md](https://github.com/apache/airflow/blob/main/AGENTS.md).

Where a source disagrees, we keep our rule: no type hints, no inheritance, a test config passed as a dict.

## Course notes

[Course conventions](https://knowledge.kitchen/content/courses/software-engineering/conventions/), [git and GitHub](https://knowledge.kitchen/content/courses/software-engineering/notes/git-and-github/) and the [writing style guide](https://knowledge.kitchen/content/courses/software-engineering/writing-style-guide/).
