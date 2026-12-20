#!/bin/sh
cd /opt/daylapu
if [ -f /opt/daylapu/.env ]; then
    set -a
    . /opt/daylapu/.env
    set +a
fi
export DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1
export DOTNET_GCHeapHardLimit=0x19000000
export ASPNETCORE_URLS=http://0.0.0.0:8000
exec /opt/daylapu/bin/DayLapu.Api --contentRoot /opt/daylapu
