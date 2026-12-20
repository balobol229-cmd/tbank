FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY DayLapu.Api/DayLapu.Api.csproj DayLapu.Api/
RUN dotnet restore DayLapu.Api/DayLapu.Api.csproj

COPY DayLapu.Api/ DayLapu.Api/
RUN dotnet publish DayLapu.Api/DayLapu.Api.csproj -c Release -o /out --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

COPY --from=build /out ./
COPY app/static ./app/static
COPY artifacts ./artifacts
COPY data/seed_pets.json ./data/seed_pets.json

ENV ASPNETCORE_URLS=http://+:8000
EXPOSE 8000

ENTRYPOINT ["dotnet", "DayLapu.Api.dll"]
