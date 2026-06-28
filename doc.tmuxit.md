
# Purpose

This thing keeps CLOSING MY DAMN TMUX SESSIONS.

Launch tmux with window arrangement determined by a config file.


# Method

Take json or yaml, convert to tmux windows, window splits, and panes.

Then per window and pane, navigate to a specific directory.

Optionally, run a specified set of commands.

Splits should be handled with a shorthand like...
- v ( . h )
	- we start with no splits
	- then we split vertically
	- then the parenthesis opens
		- implying reference to the pair of panes
		- produced in the latest action
		- the first is a dot, so we ignore it and do nothing
		- the next is an "h", so we split horizontally
		- there is no open paren after it, so we close that reference
	- then the parenthesis closes
	- note that every split action creates a pair
		- the new one and the old one
		- the first references the one further left or further top
		- the second refrences the other
		- these are the ones referenced in the parenthises
		- if the dot is the second one, then the first is being acted on
		- and if there are two dots, then it's... a pointless operation
- after that would be an array of panes
	- in the order as would be determined by their indexing
		- when using cmd-b-q
	- that array is where pane details
		- like dir and sizing actions are stored
		- and sizing action doesn't mean final size
			- nothing specifies final size
			- it's a `:resize-pane -L 30` kind of thing
		- pane data applies iteratively by index
			- fewer entries than panes means it cuts off there
			- pane entries with nothing for them can be skipped with "."
				- so like, "- ."

When an arg is passed for conf file loading and it starts with an "@", then to search for that file, it takes @{name} and replaces it with `<tmuxit python install dir>/conf.<name>.yaml`.  So `@youfast` would become `~/git/tmuxit/conf.youfast.yaml`.  It's a quick and convenient shorthand so I don't have to enter paths all the time and treat it like a list of available profiles.

And let's see, "@" by itself should list what "profiles" are available.


# Clarification

Language preference is... whatever, let's use python.

It should always create a fresh session.  This isn't maintaining a state, but an initializer.  If there's a running session by that name, just name the new session with an increment or something.

Splits are determined by a stated split order.  Resizes are also possible.

It can have a strict mode where it checks for the exitence of all intended directories from the start, and an output is provided that checks off which exist and which don't, if in verbose mode.  If not verbose, it does still errors on which ones don't exist, printing those out before quitting.

"dir:" under a window declaration makes that the default entry dir for all panes within that window.

Relative paths in "dir:" in panes start from the default dir from the window or wherever it happens to be and then move relative to that.  That OR the paths are determined ahead of time and they're passed into whatever tmux commands are being run on interpretation of this config.

---

# Undocumented (machine-found, integrate into above)

Things in the implementation not captured above.

`tmuxit init` — prints a starter config to stdout.

`note:` on a pane — a single string displayed via `clear; echo -e "...\n"` before any `commands:` run.  Handy for labeling what a pane is for.

