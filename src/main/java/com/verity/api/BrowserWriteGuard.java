package com.verity.api;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.net.URI;
import java.util.Set;
import org.springframework.web.filter.OncePerRequestFilter;

/** Keeps browser mutations on the API origin while permitting existing machine clients. */
final class BrowserWriteGuard extends OncePerRequestFilter {
    private static final Set<String> READ_METHODS = Set.of("GET", "HEAD", "OPTIONS", "TRACE");

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        return READ_METHODS.contains(request.getMethod());
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        var sites = request.getHeaders("Sec-Fetch-Site");
        if (sites.hasMoreElements() && (!"same-origin".equals(sites.nextElement()) || sites.hasMoreElements())) {
            response.setStatus(HttpServletResponse.SC_FORBIDDEN);
            return;
        }
        var origins = request.getHeaders("Origin");
        if (origins.hasMoreElements() && (!matchesOrigin(origins.nextElement(), request) || origins.hasMoreElements())) {
            response.setStatus(HttpServletResponse.SC_FORBIDDEN);
            return;
        }
        chain.doFilter(request, response);
    }

    private static boolean matchesOrigin(String value, HttpServletRequest request) {
        try {
            URI origin = URI.create(value);
            String scheme = origin.getScheme();
            if (origin.getHost() == null || (!"https".equalsIgnoreCase(scheme) && !"http".equalsIgnoreCase(scheme))
                    || origin.getRawUserInfo() != null || !origin.getRawPath().isEmpty()
                    || origin.getRawQuery() != null || origin.getRawFragment() != null) {
                return false;
            }
            int originPort = origin.getPort() >= 0 ? origin.getPort() : "https".equalsIgnoreCase(scheme) ? 443 : 80;
            return scheme.equalsIgnoreCase(request.getScheme())
                    && origin.getHost().equalsIgnoreCase(request.getServerName())
                    && originPort == request.getServerPort();
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }
}
