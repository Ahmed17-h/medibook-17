package com.medibook.servlet;

import com.google.gson.*;
import com.medibook.util.ConfigLoader;
import com.medibook.util.HttpClientHelper;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.*;
import java.io.IOException;
import java.net.URLEncoder;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

@WebServlet("/doctor-dashboard")
public class DoctorDashboardServlet extends HttpServlet {
    @Override protected void doGet(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        try {
            HttpResponse<String> doctorsResponse = HttpClientHelper.sendGet(ConfigLoader.getDoctorServiceUrl() + "/api/doctors");
            if (doctorsResponse.statusCode() != 200) { HttpClientHelper.handleApiError(req, resp, doctorsResponse, "Unable to load doctors"); return; }
            req.setAttribute("doctors", JsonParser.parseString(doctorsResponse.body()).getAsJsonArray());
            String doctor = req.getParameter("doctor_id"), date = req.getParameter("date");
            if (doctor != null && !doctor.isBlank()) {
                String query = "?doctor_id=" + URLEncoder.encode(doctor, StandardCharsets.UTF_8);
                if (date != null && !date.isBlank()) query += "&date=" + URLEncoder.encode(date, StandardCharsets.UTF_8);
                HttpResponse<String> appointments = HttpClientHelper.sendGet(ConfigLoader.getAppointmentServiceUrl() + "/api/appointments" + query);
                if (appointments.statusCode() != 200) { HttpClientHelper.handleApiError(req, resp, appointments, "Unable to load appointments"); return; }
                req.setAttribute("appointments", JsonParser.parseString(appointments.body()).getAsJsonArray());
            }
            req.setAttribute("selectedDoctor", doctor == null ? "" : doctor);
            req.setAttribute("selectedDate", date == null ? "" : date);
            req.getRequestDispatcher("doctor.jsp").forward(req, resp);
        } catch (Exception e) { HttpClientHelper.forwardError(req, resp, 503, "This service is temporarily unavailable"); }
    }
}
