# Architecture Brief: curated agent docs merge as text

## The problem
Two curated documents of a managed project are declared `merge=union`, which silently keeps both versions of a sentence edited in two branches. Nothing appends lines to them any more.

## What would newly, permanently exist
Nothing. This changes machinery that already exists: the shipped attribute template and its self-heal now declare `merge=text` for those two files.
