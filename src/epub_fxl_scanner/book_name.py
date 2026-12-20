def book_titles(config):
    title = config.title
    date = str(config.date or "")
    year = date.split("-", 1)[0]
    book_name = title or ""
    title_subtitle = book_name
    def render_authors(authors):
        if not authors:
            return
        if isinstance(authors, str):
            return authors
        assert isinstance(authors, list)
        def render_author(author):
            if isinstance(author, str):
                return author
            assert isinstance(author, dict)
            return author["name"]
        authors = ", ".join(map(render_author, authors))
        return authors
    if title:
        if config.subtitle:
            if not book_name.endswith((".", ":", "?", "!")):
                book_name += ":"
            book_name += " " + config.subtitle
        title_subtitle = book_name
        if config.editor:
            book_name = f"{render_authors(config.editor)} - {book_name}"
        elif config.author:
            book_name = f"{render_authors(config.author)} - {book_name}"
        if year:
            book_name = f"{book_name} ({year})"

    return book_name, title_subtitle
