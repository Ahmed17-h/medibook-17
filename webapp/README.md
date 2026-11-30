# MediBook web app (JSP + Servlets, Tomcat 10.x)

Pages go in `src/main/webapp/`: register.jsp, login.jsp, index.jsp, slots.jsp, book.jsp,
confirmation.jsp, my-appointments.jsp, doctor.jsp (F1), error.jsp.
Servlets go in `src/main/java/medibook/servlets/`. Add Gson (or org.json) as a dependency.
JSP pages never call Flask directly; always through a Servlet using java.net.http.HttpClient.
