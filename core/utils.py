def lembrar_email(request, email):
    """Guarda na sessão os e-mails que podem ser vistos na caixa da demo."""
    if not email:
        return
    lista = request.session.get("emails_demo", [])
    e = email.lower()
    if e not in lista:
        lista.append(e)
        request.session["emails_demo"] = lista[-5:]
