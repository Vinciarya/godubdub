from crossword.data_classes import Article, DailyNews, Persona


def select_reading(persona: Persona, news: DailyNews) -> str:
    return "\n\n".join(_what_is_read(persona, article) for article in news.articles)


def _what_is_read(persona: Persona, article: Article) -> str:
    if article.topic == persona.topic:
        return f"{article.title}\n{article.text}"
    return article.title
