from django.shortcuts import redirect
from django.contrib import messages
from functools import wraps

def roles_permitidos(*roles_permitidos):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')
            
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            user_roles = request.user.groups.values_list('name', flat=True)
            
            if not any(rol in user_roles for rol in roles_permitidos):
                messages.error(request, 'No tienes permisos para acceder a esta sección.')
                return redirect('dashboard')
            
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator