from fastapi import Request


def access_mode(request: Request) -> str:
    """« remote » si la requête arrive par le tunnel. Nginx fixe toujours cet en-tête ; l'API n'est pas joignable sans lui."""
    return "remote" if request.headers.get("x-access") == "remote" else "local"


def client_ip(request: Request) -> str | None:
    import ipaddress

    candidate = request.headers.get("x-real-ip") or (request.client.host if request.client else None)
    try:
        return str(ipaddress.ip_address(candidate)) if candidate else None
    except ValueError:
        return None
