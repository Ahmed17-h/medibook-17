package com.medibook.servlet;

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

@WebServlet("/login")
public class LoginServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        String email = req.getParameter("email");
        String password = req.getParameter("password");

        JsonObject json = new JsonObject();
        json.addProperty("email", email != null ? email.trim() : "");
        json.addProperty("password", password != null ? password : "");

        String loginUrl = ConfigLoader.getPatientServiceUrl() + "/api/patients/login";
        try {
            HttpResponse<String> response = HttpClientHelper.sendPost(loginUrl, json.toString());
            if (response.statusCode() == 200) {
                JsonObject resObj = JsonParser.parseString(response.body()).getAsJsonObject();
                int patientId = resObj.get("patient_id").getAsInt();
                String name = resObj.get("name").getAsString();

                HttpSession session = req.getSession(true);
                session.setAttribute("patient_id", patientId);
                session.setAttribute("patient_name", name);
                resp.sendRedirect("index");
            } else {
                HttpClientHelper.handleApiError(req, resp, response, "Login failed. Please check your credentials.");
            }
        } catch (Exception e) {
            HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                    "This service is temporarily unavailable, please try again");
        }
    }
}
