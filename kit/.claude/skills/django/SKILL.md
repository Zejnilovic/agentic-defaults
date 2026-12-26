---
name: django
description: Practices for server-rendered Django apps - views, forms, templates, models and their migrations, ORM queries, access checks, file uploads, the admin, management commands and tests. Use when adding or changing Django models, migrations, views, forms, templates, commands or settings, or reviewing such changes.
---

<!-- From agentic-defaults. Kit updates replace this file except a "## This project" section at the end, which belongs to the project. Edit nothing else. Rules for all work go in AGENTS.md "This project". -->

# Django

Follow the project first. Read the app's `CONTEXT.md` and one existing view with its URL, form, template and test, and copy that shape: function or class-based views, where business rules live, template layout, test runner. The project's conventions win over this list, except the stop rules at the end.

## Structure

- A view checks access, validates input with a form, calls a function, and renders or redirects. Business rules live in plain functions that tests can call without a request, not in views, templates or signals.
- Call that function directly instead of adding a signal for your own code.
- Put code in the app that owns the data. Don't add an app without a reason you can state.
- Secrets and settings that differ between environments come from the environment. Never hard-code a secret, and never run with `DEBUG = True` outside local development.
- Refer to the user model as `settings.AUTH_USER_MODEL` in model fields and `get_user_model()` elsewhere. With `USE_TZ = True`, use `django.utils.timezone.now()`, not `datetime.now()`.

## Models and migrations

A model change and its migration are one edit, in the same step and the same commit.

- Change the model, run `makemigrations <app> --name <what_it_does>`, read the generated file, then run `migrate` on the local database.
- `makemigrations` asks a question when a field seems renamed or a new field needs a default, and fails without a terminal. Never get past that with `--noinput`: it turns a rename into removing the old column and adding an empty one. Write `RenameField` or `RenameModel` in the migration yourself, and give the new field a default or `null=True`.
- Put rules that are always true in the database, not only in forms: `UniqueConstraint`, `CheckConstraint`, required fields without `null=True`.
- Never edit a migration that has run anywhere but your machine. Add a new one.
- Data migrations get their own file (`makemigrations --empty <app>`), apart from schema changes. Use `RunPython` with a reverse function, and get models with `apps.get_model()`, never by importing them.
- `(production)`: keep the running code working: add first, remove in a later release. Read the SQL (`sqlmigrate <app> <number>`) for changes to large tables, and follow the `relational-database` skill if the project has it.
- Before you report done, `makemigrations --check --dry-run` finds no changes.

## Queries

- Use `select_related` for foreign keys and `prefetch_related` for many-to-many and reverse relations that a view or template loops over. Attribute access in a template runs queries too.
- Wrap changes that belong together in `transaction.atomic()`. Catch database errors outside that block, not inside it. Send emails and start jobs with `transaction.on_commit()`.
- Use the ORM. If you need raw SQL, pass values as parameters; never build SQL from strings.
- `update()`, `bulk_create()` and `bulk_update()` skip the model's `save()` and its signals, so rules there don't run.

## Requests and forms

- Validate all input with a form. A `ModelForm` lists its `fields` one by one, never `"__all__"`.
- Check access to the specific record, not only that someone is signed in: `get_object_or_404(Invoice.objects.filter(owner=request.user), pk=pk)`, or the project's own check. In class-based views `LoginRequiredMixin` comes first.
- Change data only on POST, including delete and sign-out links. Keep CSRF protection on: `{% csrf_token %}` in every POST form, no `csrf_exempt`.
- After a successful POST, redirect. After a failed one, show the form again with its errors and what the user entered.

## Templates

- Keep autoescaping on. No `mark_safe`, `|safe` or `{% autoescape off %}` on anything a user can influence. Build HTML in Python with `format_html`, and hand data to JavaScript with `json_script`.
- Quote every attribute that holds a variable: `class="{{ value }}"`. Escaping doesn't protect an unquoted one.
- Pages also follow the `web-ux` skill if the project has it.

## Uploads

- Check size and type in the form. `DATA_UPLOAD_MAX_MEMORY_SIZE` doesn't count uploaded files.
- The file name, its extension and `content_type` come from the user, so don't trust them. Generate the stored name, and check the content of files you process or show.
- Serve private files through a view that checks access to the record, never from a public folder or URL.

## Admin

- The admin is a tool for trusted staff, not the app's interface or a replacement for its access rules.
- It saves models without your views, so a rule that lives only in a view doesn't apply there. Put it in the model or a constraint, or call the same function from the `ModelAdmin`.

## Commands and outbound calls

- Management commands are safe to run twice, raise `CommandError` when they fail, and call a function that holds the logic.
- Calls with `requests` or `httpx` always set a `timeout`. Long work goes to the project's queue or a command, not into the request.

## Tests

- Use the project's runner: Django's `TestCase` or pytest-django. Don't add the other one.
- Test business functions directly. Give each new or changed view tests through `client` for success, bad input (errors shown, nothing saved), signed out, wrong user and missing record.
- Where a page lists records with relations, assert the query count with at least two records (`assertNumQueries`, or `django_assert_num_queries` in pytest).
- The test client skips CSRF checks, so a missing `{% csrf_token %}` doesn't fail a test. Look for it in the template.
- `TestCase` never runs `on_commit` callbacks. Wrap the call in `self.captureOnCommitCallbacks(execute=True)` to test them.
- Test a data migration's function on existing rows, forward and back.

## Stop and report before

- a migration that drops or renames a table or column, changes a column's type, changes or deletes existing data, or can't be reversed,
- running `migrate` or a command against a database other than a local or test one,
- changing the user model, authentication or permission rules,
- adding a dependency,
- a breaking change to a URL or an API.
