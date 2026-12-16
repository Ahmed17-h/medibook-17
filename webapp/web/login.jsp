<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="com.medibook.util.ConfigLoader" %>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title><%= ConfigLoader.getClinicName() %> - Login</title>
    <link rel="stylesheet" href="<%= request.getContextPath() %>/css/style.css">
</head>
<body>
<header class="topbar">
    <div class="topbar-inner">
        <a class="brand" href="login.jsp"><%= ConfigLoader.getClinicName() %></a>
    </div>
</header>

<main class="container narrow">
    <section class="card">
        <h2>Patient Login</h2>
        <% if (request.getParameter("registered") != null) { %>
            <p class="alert alert-success">Registration successful! Please log in.</p>
        <% } %>
        <form action="login" method="post">
            <div class="form-group">
                <label for="email">Email:</label>
                <input type="email" id="email" name="email" autocomplete="email" required>
            </div>
            <div class="form-group">
                <label for="password">Password:</label>
                <input type="password" id="password" name="password" autocomplete="current-password" required>
            </div>
            <button type="submit" class="btn btn-block">Login</button>
        </form>
        <p class="form-footer">Don't have an account? <a href="register.jsp">Register here</a></p>
    </section>
</main>
</body>
</html>
