package com.medibook.filter;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

/**
 * Ensures unauthenticated requests to protected pages and servlets redirect to login.jsp.
 */
@WebFilter(urlPatterns = {"/index.jsp", "/slots.jsp", "/index", "/doctors", "/slots",
        "/book.jsp", "/confirmation.jsp", "/quote", "/book", "/myappointments.jsp",
        "/doctor.jsp", "/reschedule.jsp", "/myappointments", "/cancel", "/doctor-dashboard",
        "/complete", "/reschedule"})
public class AuthFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request, ServletResponse response, FilterChain chain)
            throws IOException, ServletException {
        HttpServletRequest req = (HttpServletRequest) request;
        HttpServletResponse resp = (HttpServletResponse) response;

        HttpSession session = req.getSession(false);
        if (session == null || session.getAttribute("patient_id") == null) {
            resp.sendRedirect(req.getContextPath() + "/login.jsp");
            return;
        }
        chain.doFilter(request, response);
    }
}
