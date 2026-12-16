package com.medibook.servlet;

import com.google.gson.JsonObject;
import com.medibook.util.ConfigLoader;
import com.medibook.util.HttpClientHelper;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.net.http.HttpResponse;

@WebServlet("/register")
public class RegisterServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse resp) throws ServletException, IOException {
        String name = req.getParameter("name");
        String email = req.getParameter("email");
        String phone = req.getParameter("phone");
        String password = req.getParameter("password");
        String planCode = req.getParameter("insurance_plan_code");

        JsonObject json = new JsonObject();
        json.addProperty("name", name != null ? name.trim() : "");
        json.addProperty("email", email != null ? email.trim() : "");
        json.addProperty("phone", phone != null ? phone.trim() : "");
        json.addProperty("password", password != null ? password : "");
        if (planCode != null && !planCode.trim().isEmpty() && !"NONE".equals(planCode.trim())) {
            json.addProperty("insurance_plan_code", planCode.trim());
        }

        String registerUrl = ConfigLoader.getPatientServiceUrl() + "/api/patients/register";
        try {
            HttpResponse<String> response = HttpClientHelper.sendPost(registerUrl, json.toString());
            if (response.statusCode() == 201) {
                resp.sendRedirect("login.jsp?registered=true");
            } else {
                HttpClientHelper.handleApiError(req, resp, response, "Registration failed. Please verify your details.");
            }
        } catch (Exception e) {
            HttpClientHelper.forwardError(req, resp, HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                    "This service is temporarily unavailable, please try again");
        }
    }
}
