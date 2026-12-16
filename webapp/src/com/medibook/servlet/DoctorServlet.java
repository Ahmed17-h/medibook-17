package com.medibook.servlet;

import com.google.gson.JsonArray;
import com.google.gson.JsonParser;
import com.medibook.util.ConfigLoader;
import com.medibook.util.HttpClientHelper;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.net.URLEncoder;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

@WebServlet(urlPatterns = {"/index", "/doctors"})
public class DoctorServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        HttpSession session = req.getSession(false);
        if (session == null || session.getAttribute("patient_id") == null) {
            resp.sendRedirect("login.jsp");
            return;
        }

        String specialty = req.getParameter("specialty");
        String url = ConfigLoader.getDoctorServiceUrl() + "/api/doctors";
        if (specialty != null && !specialty.trim().isEmpty()) {
            String encoded = URLEncoder.encode(specialty.trim(), StandardCharsets.UTF_8);
            url += "?specialty=" + encoded;
        }

        try {
            HttpResponse<String> response = HttpClientHelper.sendGet(url);
            if (response.statusCode() == 200) {
                JsonArray doctors = JsonParser.parseString(response.body()).getAsJsonArray();
                req.setAttribute("doctors", doctors);
                req.setAttribute("specialty", specialty != null ? specialty.trim() : "");
                req.getRequestDispatcher("index.jsp").forward(req, resp);
            } else {
                HttpClientHelper.handleApiError(req, resp, response, "Failed to fetch doctors");
            }
        } catch (Exception e) {
            HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                    "This service is temporarily unavailable, please try again");
        }
    }
}
