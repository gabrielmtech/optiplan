from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Paginação padrão da API: 50 itens por página, ajustável com ?page_size= (máximo 200)."""

    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 200
