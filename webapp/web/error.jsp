<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="com.medibook.util.ConfigLoader, com.medibook.util.HttpClientHelper" %>
<%
    String errorMessage = (String) request.getAttribute("errorMessage");
    if (errorMessage == null || errorMessage.trim().isEmpty()) {
        errorMessage = "An unexpected error occurred.";
    }
    boolean loggedIn = (session != null && session.getAttribute("patient_id") != null);
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title><%= ConfigLoader.getClinicName() %> - Error</title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<header class="topbar">
    <div class="topbar-inner">
        <a class="brand" href="<%= loggedIn ? "index" : "login.jsp" %>"><%= ConfigLoader.getClinicName() %></a>
    </div>
</header>

<main class="container narrow">
    <section class="card error-card">
        <h2>Error Encountered</h2>
        <p class="alert alert-error"><%= HttpClientHelper.escapeHtml(errorMessage) %></p>
        <% if (loggedIn) { %>
            <a href="index" class="btn">Return to Dashboard</a>
        <% } else { %>
            <a href="login.jsp" class="btn">Return to Login</a>
            <a href="register.jsp" class="btn btn-light">Register</a>
        <% } %>
    </section>
</main>
</body>
</html>
