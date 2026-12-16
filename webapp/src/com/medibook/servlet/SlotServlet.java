package com.medibook.servlet;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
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
import java.net.http.HttpResponse;

@WebServlet("/slots")
public class SlotServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        HttpSession session = req.getSession(false);
        if (session == null || session.getAttribute("patient_id") == null) {
            resp.sendRedirect("login.jsp");
            return;
        }

        String doctorIdParam = req.getParameter("doctor_id");
        if (doctorIdParam == null || doctorIdParam.trim().isEmpty()) {
            resp.sendRedirect("index");
            return;
        }

        int doctorId;
        try {
            doctorId = Integer.parseInt(doctorIdParam.trim());
            if (doctorId <= 0) {
                HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_BAD_REQUEST, "Invalid doctor ID");
                return;
            }
        } catch (NumberFormatException e) {
            HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_BAD_REQUEST, "Invalid doctor ID format");
            return;
        }

        String baseUrl = ConfigLoader.getDoctorServiceUrl() + "/api/doctors/" + doctorId;
        try {
            HttpResponse<String> docResp = HttpClientHelper.sendGet(baseUrl);
            if (docResp.statusCode() != 200) {
                HttpClientHelper.handleApiError(req, resp, docResp, "Failed to retrieve doctor details");
                return;
            }

            HttpResponse<String> slotResp = HttpClientHelper.sendGet(baseUrl + "/slots");
            if (slotResp.statusCode() != 200) {
                HttpClientHelper.handleApiError(req, resp, slotResp, "Failed to retrieve doctor slots");
                return;
            }

            JsonObject doctor = JsonParser.parseString(docResp.body()).getAsJsonObject();
            JsonArray slots = JsonParser.parseString(slotResp.body()).getAsJsonArray();

            req.setAttribute("doctor", doctor);
            req.setAttribute("slots", slots);
            req.getRequestDispatcher("slots.jsp").forward(req, resp);
        } catch (Exception e) {
            HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                    "This service is temporarily unavailable, please try again");
        }
    }
}
