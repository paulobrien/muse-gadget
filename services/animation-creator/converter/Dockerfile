FROM mcr.microsoft.com/dotnet/sdk:8.0-bookworm-slim AS build
WORKDIR /src
COPY Converter.csproj .
RUN dotnet restore -p:NuGetAudit=false
COPY AvatarEdges.cs Program.cs ./
RUN dotnet publish -c Release -o /app --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:8.0-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build /app .
ENV ASPNETCORE_URLS=http://+:8080 DOTNET_PROCESSOR_COUNT=1
USER app
EXPOSE 8080
ENTRYPOINT ["dotnet","Converter.dll"]
