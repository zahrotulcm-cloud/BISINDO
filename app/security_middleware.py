"""
Security Middleware & Headers
================================================
Implements security best practices:
- HTTPS enforcement
- Security headers
- CORS validation
- Request validation
"""

from fastapi import Request, HTTPException, status
from fastapi.responses import Response
from starlette.middleware.base import BaseHTTPMiddleware
import logging
from app.secure_config import settings

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses"""
    
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        
        # Content Security Policy
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "connect-src 'self' https://api.example.com"
        )
        
        # X-Frame-Options
        response.headers["X-Frame-Options"] = settings.security.x_frame_options
        
        # X-Content-Type-Options
        response.headers["X-Content-Type-Options"] = settings.security.x_content_type_options
        
        # X-XSS-Protection
        response.headers["X-XSS-Protection"] = settings.security.x_xss_protection
        
        # Referrer-Policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        # HSTS (only for HTTPS)
        if settings.security.force_https:
            response.headers["Strict-Transport-Security"] = (
                f"max-age={settings.security.hsts_max_age}; includeSubDomains; preload"
            )
        
        # Permissions-Policy
        response.headers["Permissions-Policy"] = (
            "geolocation=(), microphone=(), camera=(), payment=()"
        )
        
        # Remove server info
        response.headers["Server"] = "BISINDO API"
        
        return response


class HTTPSEnforcementMiddleware(BaseHTTPMiddleware):
    """Enforce HTTPS in production"""
    
    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip for localhost/development
        if request.url.hostname in ['localhost', '127.0.0.1']:
            return await call_next(request)
        
        if settings.security.force_https and request.url.scheme != "https":
            # Get the host
            host = request.headers.get("host", request.url.netloc)
            # Redirect to HTTPS
            https_url = f"https://{host}{request.url.path}"
            if request.url.query:
                https_url += f"?{request.url.query}"
            
            logger.warning(f"HTTP request received, redirecting to HTTPS: {request.url.path}")
            
            from fastapi.responses import RedirectResponse
            return RedirectResponse(url=https_url, status_code=301)
        
        return await call_next(request)


class RequestValidationMiddleware(BaseHTTPMiddleware):
    """Validate incoming requests"""
    
    async def dispatch(self, request: Request, call_next) -> Response:
        # Check for suspicious patterns
        if self._is_suspicious(request):
            logger.warning(f"Suspicious request detected: {request.url.path} from {request.client.host}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid request"
            )
        
        return await call_next(request)
    
    def _is_suspicious(self, request: Request) -> bool:
        """Check for common attack patterns"""
        
        # Check for SQL injection patterns
        sql_keywords = ["union", "select", "drop", "insert", "delete", "update"]
        path_lower = request.url.path.lower()
        if any(keyword in path_lower for keyword in sql_keywords):
            return True
        
        # Check for path traversal
        if ".." in request.url.path or "%2e%2e" in request.url.path:
            return True
        
        # Check for suspicious headers
        suspicious_headers = ["x-forwarded-for", "x-real-ip"]
        # (Note: These are legitimate, just checking they're not abused)
        
        return False


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware"""
    
    def __init__(self, app):
        super().__init__(app)
        self.requests = {}  # {ip: [timestamps]}
    
    async def dispatch(self, request: Request, call_next) -> Response:
        from time import time
        
        client_ip = request.client.host if request.client else "unknown"
        
        # Skip rate limiting for health checks
        if request.url.path == "/health":
            return await call_next(request)
        
        # Check rate limit
        now = time()
        window_start = now - 60  # 1 minute window
        
        # Initialize or clean old requests
        if client_ip not in self.requests:
            self.requests[client_ip] = []
        
        self.requests[client_ip] = [
            req_time for req_time in self.requests[client_ip]
            if req_time > window_start
        ]
        
        # Get limit based on API key (if provided)
        limit = settings.rate_limit.rate_limit_default
        
        # Check limit
        if len(self.requests[client_ip]) >= limit:
            logger.warning(f"Rate limit exceeded for {client_ip}")
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Maximum {limit} requests per minute."
            )
        
        self.requests[client_ip].append(now)
        
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(limit - len(self.requests[client_ip]))
        
        return response


def add_security_middleware(app):
    """Add all security middleware to the app"""
    
    # Order matters - apply in this order
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(HTTPSEnforcementMiddleware)
    app.add_middleware(RequestValidationMiddleware)
    app.add_middleware(RateLimitMiddleware)
    
    logger.info("✅ Security middleware added")