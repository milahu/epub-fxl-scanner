# Handle Ctrl+C in Qt app

> Please implement the code as described by the comment on /media/ZYDFB0M9_24TB/root/home/user/src/milahu/epub-fxl-scanner/bin/view-pages.py:3
>
> The comment is:
> the qt app should exit when i enter Ctrl+C in the terminal
>
> Replace the comment with your implementation.
> Optimize for speed. Don't over-explore or over-check your work other than what is absolutely necessary to implement the comment.
> Once you are done, remove the comment.

<details><summary>2 previous messages</summary>

> I’ll check how the script starts Qt, then make the smallest change needed for terminal Ctrl+C.
>
> <details><summary>Edited a file, ran a command</summary>
>
> - Ran `head -45 bin/view-pages.py; tail -35 bin/view-pages.py`
> - Wrote `./bin/view-pages.py` (+2 -3)
>
> </details>
</details>

Implemented Ctrl+C handling in `bin/view-pages.py` using the default SIGINT handler and removed the TODO comment.
