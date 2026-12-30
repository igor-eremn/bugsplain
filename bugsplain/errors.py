import difflib



class BugsplainError(Exception):
    """A problem to show the user as one plain message, without a stack trace."""


def check_known(names, options, what):
    """Raise for the first name that isn't in `options`, and suggest the closest one that is."""
    for name in names:
        if name not in options:
            close = difflib.get_close_matches(str(name), list(options), 1, 0.5)
            hint = f"Did you mean `{close[0]}`?" if close else f"Known: {', '.join(options) or 'none'}."
            raise BugsplainError(f"{what} `{name}` is unknown. {hint}")
